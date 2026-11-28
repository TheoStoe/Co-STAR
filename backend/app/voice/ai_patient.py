"""Live AI session: the doctor phone records and talks alone; at the end of each doctor turn an LLM answers as the patient, spoken by Aura-2."""
import asyncio
import re
import time
from datetime import datetime, timezone

import anthropic
import openai

from app.voice import hints
from app.voice.common import SAMPLE_RATE_OUT, err_text, key, log, ms_after, norm, setting
from app.voice.common import is_echo as common_is_echo
from app.voice.cues import write_row
from app.voice.stt import Flux
from app.voice.tts import Owner, Tts

AI_VOICE = setting("AI_PATIENT_VOICE", "aura-2-orion-en")  # a calm male voice for Thomas; a case can set its own
AI_SPEED = setting("AI_PATIENT_SPEED", "1.0")  # normal pace: this is a conversation, not a cue
MAX_TOKENS = 150
BARGE_IN_WORDS = 2  # a one-word "okay" or "mhm" while the patient talks is a backchannel, not a new question
ECHO_MATCH = 0.7  # share of heard words that are in the patient's own reply: the mic heard the speaker
ECHO_TAIL_S = 1.5  # the reply can still echo this long after its estimated playback end
PLAYBACK_MARGIN_S = 0.3  # the phone starts playing a little after the server forwarded the audio
BYTES_PER_S_OUT = SAMPLE_RATE_OUT * 2
SENTENCE_END = re.compile(r"(?<=[.?!])\s+")
STAGE = re.compile(r"\*[^*]*\*|\([^)]*\)|\[[^\]]*\]")  # "*sighs*", "(pause)": never read these aloud

SYSTEM_PROMPT = """You play the patient in a role-play that trains medical students in history taking. A student plays the doctor and talks to you by voice. Speech recognition turns the doctor's words into text, and a speech synthesizer reads your answer aloud, so write only the words the patient says.

Stay in role as the patient from the briefing below, all the time:
- Answer in one or two short spoken sentences, usually under 25 words, in plain everyday words. No lists, no stage directions, no asterisks, no emojis.
- Answer only what the doctor asked. Do not volunteer other symptoms or facts; the doctor has to ask for them.
- Stay consistent with the briefing and with everything you said earlier in this conversation. If the briefing does not cover a question, give a plain answer that fits the case, and keep to it afterwards.
- You are a lay person: no medical words, never diagnose yourself, never give medical advice. If the doctor uses a medical word you would not know, ask what it means.
- Never say or hint that you are an AI, a model or part of an exercise, whatever the doctor says.
- If the doctor's words make no sense (the speech recognition may garble them), ask them briefly to say it again.
- Write numbers the way you would say them ("seven out of ten", "twenty a day").

How this patient talks:
{persona}"""


def system_text(case) -> str:
    # Byte-identical on every call so the prompt cache hits.
    return f"{SYSTEM_PROMPT.format(persona=case.persona)}\n\n<briefing>\n{case.briefing}\n</briefing>"


def build_messages(turns: list[dict]) -> list[dict]:
    """Doctor turns as user, patient turns as assistant; same-role neighbours merged; starts and ends with the doctor."""
    msgs: list[dict] = []
    for t in turns:
        role = "assistant" if t.get("role") == "patient" else "user"
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += " " + t["text"]
        else:
            msgs.append({"role": role, "content": t["text"]})
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    return msgs


def is_echo(text: str, spoken: str) -> bool:
    return common_is_echo(text, spoken, ECHO_MATCH)


def clean(text: str) -> str:
    return " ".join(STAGE.sub("", text).replace('"', "").split())


class Reply(Owner):
    """One patient answer: LLM text, TTS audio to the doctor phone, timings."""

    def __init__(self, ai, audio_id: int, doctor_text: str, t0: float, eot_delay):
        self.ai, self.id, self.doctor_text, self.t0, self.eot_delay = ai, audio_id, doctor_text, t0, eot_delay
        self.started = time.time()
        self.text = ""  # what went to the TTS so far
        self.task: asyncio.Task | None = None
        self.llm = None
        self.eager = False  # the text came from a draft started at EagerEndOfTurn
        self.cancelled = False
        self.ended = False
        self.first_token_at = self.first_sentence_at = self.first_audio_at = self.played_at = None
        self.audio_bytes = 0

    def playback_end(self) -> float:
        return (self.first_audio_at or time.perf_counter()) + self.audio_bytes / BYTES_PER_S_OUT + PLAYBACK_MARGIN_S

    async def audio(self, data: bytes):
        if self.cancelled:
            return
        room = self.ai.room
        if self.first_audio_at is None:
            self.first_audio_at = time.perf_counter()
            await room.send("doctor", {"type": "audio_start", "audioId": self.id, "kind": "patient_voice", "sampleRate": SAMPLE_RATE_OUT})
            await self.ai.set_speaking(self)
        self.audio_bytes += len(data)
        await room.send("doctor", data)

    async def end(self):
        if self.ended:
            return
        self.ended = True
        if self.first_audio_at is not None:
            await self.ai.room.send("doctor", {"type": "audio_end", "audioId": self.id})
            self.ai.spawn(self.ai.speaking_off_later(self))
        if not self.cancelled:
            self.ai.log_reply(self)


class Draft:
    """An answer started at EagerEndOfTurn, before Flux is sure the doctor finished; used if EndOfTurn brings the same words."""

    def __init__(self, text: str):
        self.key = norm(text)
        self.deltas: list[str] = []
        self.done = False
        self.failed = False
        self.changed = asyncio.Event()
        self.llm = None
        self.first_token_at = None
        self.task: asyncio.Task | None = None

    async def replay(self):
        i = 0
        while True:
            while i < len(self.deltas):
                yield self.deltas[i]
                i += 1
            if self.done:
                return
            self.changed.clear()
            await self.changed.wait()


class AiPatient:
    def __init__(self, room):
        self.room = room
        self.case = room.case
        self.flux: Flux | None = None
        self.tts = Tts(self.case.voice or AI_VOICE, self.case.voice_speed or AI_SPEED, self.error)
        self.tasks: set[asyncio.Task] = set()
        self.closed = False
        self.llm = anthropic.AsyncAnthropic(api_key=key("ANTHROPIC_API_KEY") or None)
        cer_key = key("CEREBRAS_API_KEY")
        self.cerebras = openai.AsyncOpenAI(base_url=hints.CEREBRAS_URL, api_key=cer_key, timeout=5, max_retries=0) if cer_key else None
        self.system = system_text(self.case)
        self.turns: list[dict] = [{"index": t["index"], "role": t["role"], "text": t["text"]}
                                  for t in room.store.get_turns(room.session_id, "live")]
        self.reply: Reply | None = None  # the answer being made or spoken
        self.speaking: Reply | None = None  # the reply the doctor phone was told is speaking
        self.recent: list[Reply] = []  # replies that can still echo into the mic
        self.draft: Draft | None = None
        self.turn_started: float | None = None  # wall time of the doctor's StartOfTurn

    def spawn(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    async def error(self, message: str):
        log(f"error [{self.room.session_id}]: {message}")
        await self.room.broadcast({"type": "error", "message": message})

    # ---- control ----

    async def start(self):
        self.open_flux()
        try:
            async with self.tts.lock:
                await self.tts.ensure()
        except Exception as e:
            await self.error(f"Could not connect to Deepgram TTS (will retry on the next answer): {e}")
        if self.cerebras is None:
            self.spawn(self.warm_haiku())

    async def warm_haiku(self):
        try:  # writes the prompt cache, so the first real answer reads it
            await self.llm.messages.create(model=hints.MODEL, max_tokens=1, thinking={"type": "disabled"},
                                           system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
                                           messages=[{"role": "user", "content": "Hello."}])
        except Exception as e:
            log(f"haiku warm-up failed: {err_text(e)}")

    def open_flux(self):
        self.flux = Flux(self.on_turn, self.error)
        self.spawn(self.flux.open())

    async def audio(self, data: bytes):
        if self.closed:
            return
        if self.flux is None or self.flux.dead:
            self.open_flux()
        await self.flux.send(data)

    async def pause(self):
        flux, self.flux = self.flux, None
        if flux:
            await flux.close()
        await self.barge_in(clear=False)

    async def close(self):
        self.closed = True
        await self.pause()
        await self.tts.close()
        for task in list(self.tasks):
            task.cancel()

    def playback_started(self, m: dict):
        r = self.reply
        if r and r.id == m.get("audioId") and r.played_at is None:
            r.played_at = time.perf_counter()

    # ---- the doctor's turns ----

    def echo(self, text: str) -> bool:
        now = time.perf_counter()
        self.recent = [r for r in self.recent if r.first_audio_at is None or r.playback_end() + ECHO_TAIL_S > now]
        spoken = " ".join(r.text for r in self.recent)
        return bool(spoken) and is_echo(text, spoken)

    def busy(self) -> bool:
        """An answer is being made or its audio is still playing on the phone."""
        r = self.reply
        return r is not None and not r.cancelled and (not r.ended or r.playback_end() > time.perf_counter())

    async def on_turn(self, m: dict, t0: float):
        event = m.get("event")
        text = (m.get("transcript") or "").strip()
        if event == "EndOfTurn":
            return await self.end_of_turn(m, text, t0)
        if event == "StartOfTurn":
            self.turn_started = time.time()
        elif event == "EagerEndOfTurn" and text and not self.echo(text):
            self.start_draft(text)
        elif event == "TurnResumed":
            self.drop_draft()
        if (event in ("StartOfTurn", "Update") and self.busy() and len(norm(text).split()) >= BARGE_IN_WORDS
                and not self.echo(text)):
            log(f"barge-in: {text}")
            await self.barge_in()

    async def end_of_turn(self, m: dict, text: str, t0: float):
        if not text:
            return
        if self.echo(text):
            log(f"ignored own echo: {text}")
            return
        eot_delay = self.flux.eot_delay_ms(m) if self.flux else None
        d, self.draft = self.draft, None
        use = d if d and d.key == norm(text) and not (d.failed and not d.deltas) else None
        if d and not use:
            d.task.cancel()
        await self.barge_in()  # a new doctor turn always wins over an older answer
        self.add_turn("doctor", text, self.turn_started or time.time())
        self.turn_started = None
        log(f"DOCTOR: {text}{' (eager draft)' if use else ''}")
        r = Reply(self, self.room.new_id(), text, t0, eot_delay)
        self.reply = r
        self.recent.append(r)
        r.task = self.spawn(self.answer(r, build_messages(self.turns), use))

    def start_draft(self, text: str):
        if self.draft and self.draft.key == norm(text):
            return
        self.drop_draft()
        d = self.draft = Draft(text)
        d.task = self.spawn(self.fill(d, build_messages(self.turns + [{"role": "doctor", "text": text}])))

    def drop_draft(self):
        d, self.draft = self.draft, None
        if d:
            d.task.cancel()

    async def fill(self, d: Draft, messages: list[dict]):
        try:
            async for delta in self.stream_llm(d, messages):
                if d.first_token_at is None:
                    d.first_token_at = time.perf_counter()
                d.deltas.append(delta)
                d.changed.set()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            d.failed = True
            log(f"draft failed: {err_text(e)}")
        finally:
            d.done = True
            d.changed.set()

    async def barge_in(self, clear=True):
        r, self.reply = self.reply, None
        if r is None or r.ended and r.playback_end() <= time.perf_counter():
            return
        r.cancelled = True
        if r.task and not r.task.done():
            r.task.cancel()
            await asyncio.wait([r.task])
        if clear and r.first_audio_at is not None:
            await self.room.send("doctor", {"type": "audio_clear"})
        async with self.tts.lock:
            if self.tts.owner is r:
                await self.tts.stop_current()
        await r.end()
        await self.speaking_off(r)

    def add_turn(self, role: str, text: str, started: float):
        idx = self.turns[-1]["index"] + 1 if self.turns else 0
        self.turns.append({"index": idx, "role": role, "text": text})
        self.room.store.add_turn(self.room.session_id, "live", idx, role, text, self.room.live_seconds(started))
        self.room.turn_changed(idx)

    # ---- the answer ----

    async def answer(self, r: Reply, messages: list[dict], draft: Draft | None = None):
        buf = ""
        r.eager = draft is not None
        try:
            async with self.tts.lock:
                await self.tts.ensure()
                await self.tts.begin(r)
                async for delta in (draft.replay() if draft else self.stream_llm(r, messages)):
                    if r.first_token_at is None:
                        r.first_token_at = draft.first_token_at if draft else time.perf_counter()
                        r.llm = draft.llm if draft else r.llm
                    buf += delta
                    *done, buf = SENTENCE_END.split(buf)
                    for s in done:
                        await self.say(r, s)
                if buf.strip():
                    await self.say(r, buf)
                await self.tts.finish(r)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.error(f"AI patient error: {err_text(e)}")
            async with self.tts.lock:
                if self.tts.owner is r:
                    await self.tts.stop_current()
        finally:
            if draft:
                draft.task.cancel()
            if r.text:  # also a cut-off answer: the doctor heard the start of it
                self.add_turn("patient", r.text, r.started)
                log(f"PATIENT{' (cut off)' if r.cancelled else ''}: {r.text}")

    async def say(self, r: Reply, sentence: str):
        s = clean(sentence)
        if not s:
            return
        if r.first_sentence_at is None:
            r.first_sentence_at = time.perf_counter()
        r.text = f"{r.text} {s}".strip()
        await self.tts.say(s)

    async def stream_llm(self, r: Reply, messages: list[dict]):
        if self.cerebras is not None:
            got = False
            try:
                r.llm = "cerebras"
                stream = await self.cerebras.chat.completions.create(
                    model=hints.CEREBRAS_MODEL, stream=True, max_completion_tokens=MAX_TOKENS,
                    reasoning_effort="none",  # reasoning is on by default and would cost seconds
                    messages=[{"role": "system", "content": self.system}] + messages)
                async for chunk in stream:
                    delta = chunk.choices[0].delta.content if chunk.choices else None
                    if delta:
                        got = True
                        yield delta
                return
            except asyncio.CancelledError:
                raise
            except Exception as e:
                if got:
                    raise
                log(f"cerebras failed, using haiku: {err_text(e)}")
        r.llm = "haiku"
        async with self.llm.messages.stream(
            model=hints.MODEL, max_tokens=MAX_TOKENS,
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
            thinking={"type": "disabled"},  # thinking would add about a second before the first word
            output_config={"effort": "low"},
        ) as stream:
            async for text in stream.text_stream:
                yield text

    # ---- speaking state ----

    async def set_speaking(self, r: Reply):
        if self.speaking is None:
            await self.room.send("doctor", {"type": "speaking", "active": True})
        self.speaking = r

    async def speaking_off(self, r: Reply):
        if self.speaking is r:
            self.speaking = None
            await self.room.send("doctor", {"type": "speaking", "active": False})

    async def speaking_off_later(self, r: Reply):
        await asyncio.sleep(max(0.0, r.playback_end() - time.perf_counter()))
        await self.speaking_off(r)

    def log_reply(self, r: Reply):
        played = ms_after(r.t0, r.played_at)
        forwarded = ms_after(r.t0, r.first_audio_at)
        to_audio = played if played is not None else forwarded
        row = {
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "session_id": self.room.session_id, "mode": "ai",
            "path": "ai_patient", "eager": r.eager, "audio_id": r.id, "turn_text": r.doctor_text, "reply": r.text, "llm": r.llm,
            "speech_end_to_audio_ms": r.eot_delay + to_audio if r.eot_delay is not None and to_audio is not None else None,
            "speech_end_basis": "playback" if played is not None else "forwarded",
            "flux_eot_delay_ms": r.eot_delay,
            "llm_first_token_ms": ms_after(r.t0, r.first_token_at),
            "first_sentence_ms": ms_after(r.t0, r.first_sentence_at),
            "audio_forwarded_ms": forwarded,
            "playback_start_ms": played,
            "audio_s": round(r.audio_bytes / BYTES_PER_S_OUT, 2),
        }
        write_row(row)
        log(f"ai reply s2a={row['speech_end_to_audio_ms']} ({row['speech_end_basis']}) eot={r.eot_delay} "
            f"eager={r.eager} llm={row['llm_first_token_ms']} sent1={row['first_sentence_ms']} fwd={forwarded} play={played} [{r.llm}]")
