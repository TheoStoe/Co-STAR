"""Live partner session: doctor phone mic (hears both students) -> Flux -> catalog classifier (per question sentence) or cue LLM -> cue + audio to the patient phone.

Ported from prototype/server.py; the tuned logic (thresholds, cancel on revision, duplicate guard, tts lock) is unchanged.
"""
import asyncio
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import anthropic
import openai

from app.voice import catalog, hints, role_score
from app.voice.common import LOG_FILE, SAMPLE_RATE_OUT, err_text, is_echo, key, log, ms_after, norm, since_ms
from app.voice.stt import Flux
from app.voice.tts import Owner, Tts

FAST_HINT_CONFIDENCE = 0.9  # "fast hints" (off): a sentence hit this sure would go out before EndOfTurn
MAX_CLASSIFY_IN_FLIGHT = 4  # per turn; more sentences wait for a free slot
MIN_REST_WORDS = 2  # a rest after the last "?" shorter than this ("Okay.", "Yes.") is not a question
NOT_QUESTION_SURE = 0.8  # all parts this sure "not a question": the LLM only labels the role
GAP_PCM = b"\x00\x00" * 6000  # 250 ms of 24 kHz silence between the parts of a combined cue
DUPLICATE_WINDOW_S = 10.0  # seen live: one question split into two turns gave the same cue twice
PLAYBACK_WAIT_S = 5.0
CLASSIFY_TIMEOUT_S = 3.0  # a hung classifier must not hold back the LLM fallback
AUDIO_CHUNK = 9600  # 200 ms of 24 kHz s16le
CUE_ECHO_MARGIN_S = 0.5  # the phone starts playing a little after the server forwarded the cue
MAX_KEYWORD_WORDS = 5  # API.md: a cue keyword has at most 5 words
SPEAK_BRIEFING = False  # role brief facts go to the screen only
FAST_HINTS = False

catalog_audio: dict[str, dict[str, bytes]] = {}  # case id -> entry id -> PCM, loaded once per process
catalog_audio_lock = asyncio.Lock()

AND_QUESTION = re.compile(r",?\s+and\s+(?=(?:when|what|where|who|how|why|do|does|did|have|has|had|are|is|any|can)\b)", re.I)


def sentences(text: str) -> list[str]:
    out = []
    for s in re.split(r"(?<=[.?!])\s+", text.strip()):  # "3.5" stays whole: no space after the dot
        if s.endswith("?"):  # Flux writes two questions asked in one breath as "..., and when ...?": judge each alone
            out += [p if p.endswith("?") else p + "?" for p in AND_QUESTION.split(s) if p]
        elif s:
            out.append(s)
    return out


def keyword(text: str) -> str:
    return " ".join(text.split()[:MAX_KEYWORD_WORDS])


async def load_catalog_audio(case) -> dict[str, bytes]:
    async with catalog_audio_lock:
        if case.id not in catalog_audio:
            catalog_audio[case.id] = await catalog.load_audio(key("DEEPGRAM_API_KEY"), case)
        return catalog_audio[case.id]


@dataclass
class Cue(Owner):
    """A spoken cue; its id is also the audioId of its audio."""
    id: int
    turn_index: int
    text: str  # spoken words; the duplicate guard compares these
    room: object = None
    early: bool = False
    # Absolute perf_counter times: ms are computed when the row is built.
    classified_at: float | None = None
    call_ms: int | None = None
    sent_at: float | None = None
    tts_first_byte_at: float | None = None
    forwarded_at: float | None = None  # audio_start + first chunk forwarded to the phone
    played_at: float | None = None  # playback_started arrived
    client_delay_ms: float | None = None
    audio_bytes: int = 0
    first_audio: asyncio.Event = field(default_factory=asyncio.Event)
    played: asyncio.Event = field(default_factory=asyncio.Event)

    def playback_end(self) -> float:
        return (self.forwarded_at or 0.0) + self.audio_bytes / (SAMPLE_RATE_OUT * 2) + CUE_ECHO_MARGIN_S

    async def audio(self, data: bytes):  # live TTS audio
        self.audio_bytes += len(data)
        if self.forwarded_at is None:
            self.tts_first_byte_at = time.perf_counter()
            await self.room.send("patient", {"type": "audio_start", "audioId": self.id, "kind": "cue", "sampleRate": SAMPLE_RATE_OUT})
            await self.room.send("patient", data)
            self.forwarded_at = time.perf_counter()
            self.first_audio.set()
        else:
            await self.room.send("patient", data)

    async def end(self):
        if self.forwarded_at is not None:
            await self.room.send("patient", {"type": "audio_end", "audioId": self.id})


@dataclass
class Part:
    """One question sentence (or the rest after the last "?") of the turn in progress, with its classify call."""
    text: str
    turns: list[dict]  # classifier input: finished turns, the earlier part of this turn, this sentence
    task: asyncio.Task | None = None
    match: catalog.Match | None = None
    call_ms: int | None = None
    started_at: float = field(default_factory=time.perf_counter)
    done_at: float | None = None
    sent: bool = False  # its fast hint is being sent: not cancelled

    def hit(self) -> bool:
        return self.match is not None and self.match.entry is not None


@dataclass
class Turn:
    """The turn Flux is still transcribing."""
    index: int
    started: float = field(default_factory=time.time)
    started_perf: float = field(default_factory=time.perf_counter)
    parts: dict[str, Part] = field(default_factory=dict)  # by normalised sentence: interim text can be revised
    latest: set[str] = field(default_factory=set)  # part keys in the newest transcript
    slots: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(MAX_CLASSIFY_IN_FLIGHT))
    calls: int = 0  # classify calls started (cost)
    eager_at: float | None = None
    ended: bool = False  # EndOfTurn arrived: run_turn sends the rest
    sent_ids: set[str] = field(default_factory=set)  # catalog entries already sent for this turn
    hints: list[Cue] = field(default_factory=list)  # spoken cues sent for this turn, in order
    notes: list[str] = field(default_factory=list)  # keywords of screen-only cues
    sent_count: int = 0  # cue groups sent (spoken and screen-only)
    suppressed: bool = False  # a cue of this turn was a duplicate and not sent


class CueSession:
    def __init__(self, room):
        self.room = room
        self.case = room.case
        self.flux: Flux | None = None
        self.tts = Tts(catalog.TTS_MODEL, catalog.TTS_SPEED, self.error)
        self.tasks: set[asyncio.Task] = set()
        self.closed = False
        self.llm = anthropic.AsyncAnthropic(api_key=key("ANTHROPIC_API_KEY") or None)
        cer_key = key("CEREBRAS_API_KEY")
        self.cerebras = openai.AsyncOpenAI(base_url=hints.CEREBRAS_URL, api_key=cer_key, timeout=5, max_retries=0) if cer_key else None
        oai_key = key("OPENAI_API_KEY")
        self.oai = openai.AsyncOpenAI(api_key=oai_key, timeout=CLASSIFY_TIMEOUT_S, max_retries=0) if oai_key else None
        # Turns of this phase so far (a restarted server goes on where the store left off).
        self.turns: list[dict] = [{"index": t["index"], "role": t["role"], "text": t["text"]}
                                  for t in room.store.get_turns(room.session_id, "live")]
        self.invented_facts: list[str] = list(self.case.prepared_facts)  # the LLM stays consistent with the catalog
        self.classify_error_sent = False
        self.hints: dict[int, Cue] = {}
        self.cur: Turn | None = None  # turn in progress, until its EndOfTurn
        self.last_cue: tuple[str, float] | None = None  # (text, perf_counter) of the last cue sent
        self.role_scores: dict[int, int] = {}  # patient turn index -> rating of the acting up to that turn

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
        """Warms everything up at start_live: catalog audio, classifier, Flux, TTS."""
        if self.oai:
            self.spawn(self.warm_classifier())  # the first call on a new connection is slow
        else:
            await self.error("OPENAI_API_KEY missing in .env: the catalog classifier is off, all cues come from the LLM")
        self.open_flux()
        try:
            await load_catalog_audio(self.case)
        except Exception as e:  # catalog cues then fall back to live TTS; next session retries
            await self.error(f"Could not prepare catalog audio: {err_text(e)}")
        try:
            async with self.tts.lock:
                await self.tts.ensure()
        except Exception as e:
            await self.error(f"Could not connect to Deepgram TTS (will retry on next cue): {e}")

    def open_flux(self):
        self.flux = Flux(self.on_turn, self.error)
        self.cur = None
        self.spawn(self.flux.open())

    async def warm_classifier(self):
        try:
            await catalog.classify(self.oai, self.case, [{"index": 0, "role": None, "text": "Hello."}])
        except Exception as e:
            log(f"classifier warm-up failed: {err_text(e)}")

    async def audio(self, data: bytes):
        if self.closed:
            return
        if self.flux is None or self.flux.dead:
            self.open_flux()  # first frame after a drop or a pause
        await self.flux.send(data)

    async def pause(self):
        """The recording phone left: stop paying for Flux; the next frame opens a new stream."""
        flux, self.flux = self.flux, None
        if flux:
            await flux.close()

    async def close(self):
        self.closed = True
        await self.pause()
        await self.tts.close()
        for task in list(self.tasks):
            task.cancel()

    def playback_started(self, m: dict):
        h = self.hints.get(m.get("audioId"))
        if h and h.played_at is None:
            h.played_at = time.perf_counter()
            h.client_delay_ms = m.get("clientDelayMs")
            h.played.set()

    # ---- speech to text ----

    async def on_turn(self, m: dict, t0: float):
        event = m.get("event")
        text = (m.get("transcript") or "").strip()
        if event in ("EagerEndOfTurn", "TurnResumed"):
            log(f"turn {len(self.turns)} {'eager' if event == 'EagerEndOfTurn' else 'resumed'}: {text}")
        if not text:
            return
        if event == "EndOfTurn":
            return await self.end_of_turn(m, text, t0)
        self.observe(text, event)

    async def end_of_turn(self, m: dict, text: str, t0: float):
        eot_delay = self.flux.eot_delay_ms(m) if self.flux else None
        final = self.observe(text, "EndOfTurn")
        turn, self.cur = self.cur, None
        if self.cue_echo(turn, text):
            for p in turn.parts.values():
                p.task.cancel()
            return log(f"ignored cue echo: {text}")
        turn.ended = True  # set before any await: a classify finishing from now on is left to run_turn
        idx = turn.index
        self.turns.append({"index": idx, "role": None, "text": text})
        snapshot = [dict(t) for t in self.turns]
        if idx == 0:
            self.turns[0]["role"] = "doctor"  # the doctor greets first; later turns see it at once
        log(f"TURN {idx}: {text}")
        self.room.store.add_turn(self.room.session_id, "live", idx, self.turns[-1]["role"], text,
                                 self.room.live_seconds(turn.started))
        self.room.turn_changed(idx)
        self.spawn(self.run_turn(turn, final, snapshot, list(self.invented_facts), t0, eot_delay))

    def cue_echo(self, turn: Turn, text: str) -> bool:
        """The recording phone heard a cue it is playing: speech that began during the cue and (nearly) repeats it.
        The actor saying the cue aloud afterwards is a real turn: it starts after the cue ended."""
        return any(h.forwarded_at is not None and turn.started_perf <= h.playback_end() and is_echo(text, h.text)
                   for h in list(self.hints.values())[-3:])

    # ---- per-question classification while the turn is in progress ----

    def observe(self, text: str, event: str) -> list[Part]:
        """Starts a classify for every new question sentence; returns the parts of this transcript in spoken order."""
        turn = self.cur = self.cur or Turn(len(self.turns))
        if event == "EagerEndOfTurn":
            turn.eager_at = time.perf_counter()
        if not self.oai:
            return []
        sents = sentences(text)
        last_q = max((i for i, s in enumerate(sents) if s.endswith("?")), default=-1)
        wanted = [(norm(s), s, " ".join(sents[:i])) for i, s in enumerate(sents) if s.endswith("?")]
        rest = " ".join(sents[last_q + 1:])
        rest_key = norm(rest)
        # Flux sometimes drops the "?": the rest is classified at (eager) end of turn, and kept while it stays the same.
        if rest_key and (last_q < 0 or len(rest_key.split()) >= MIN_REST_WORDS) and (
                event in ("EagerEndOfTurn", "EndOfTurn") or rest_key in turn.parts):
            wanted.append((rest_key, rest, " ".join(sents[:last_q + 1])))
        wanted = [w for w in wanted if w[0]]
        turn.latest = {k for k, _, _ in wanted}
        for k, p in list(turn.parts.items()):
            # Revised away: stop the call. A finished result is kept, Flux often brings the sentence back.
            if k not in turn.latest and not p.task.done() and not p.sent:
                p.task.cancel()
                del turn.parts[k]
        for k, s, earlier in wanted:
            if k not in turn.parts:
                ctx = [dict(t) for t in self.turns] + [{"index": turn.index, "role": None, "text": x} for x in (earlier, s) if x]
                p = turn.parts[k] = Part(s, ctx)
                p.task = self.spawn(self.classify_part(turn, k, p))
        return [turn.parts[k] for k, _, _ in wanted]

    async def classify_part(self, turn: Turn, k: str, p: Part):
        async with turn.slots:
            turn.calls += 1
            p.match, p.call_ms = await self.classify(p.turns)
        p.done_at = time.perf_counter()
        m = p.match
        log(f"turn {turn.index} part {'(ended) ' if turn.ended else ''}{m.choice if m else 'ERROR'} "
            f"{m.confidence if m else 0:.2f} {p.call_ms} ms | {p.text}")
        if (FAST_HINTS and not turn.ended and k in turn.latest and p.hit()
                and m.confidence >= FAST_HINT_CONFIDENCE and m.entry.id not in turn.sent_ids):
            p.sent = True
            await self.send_cue(turn, [m.entry], [p], early=True)

    async def cue_message(self, turn_index: int, cue_id: int, topic: str, kw: str, spoken: bool):
        self.room.store.add_cue(self.room.session_id, turn_index, topic, kw, spoken)
        await self.room.send("patient", {"type": "cue", "id": cue_id, "topic": topic, "keyword": kw, "spoken": spoken})

    async def send_cue(self, turn: Turn, entries: list, parts: list[Part], early=False) -> Cue | None:
        """One cue card per catalog entry; the entries that may be spoken share one audio (the first spoken card's id)."""
        turn.sent_ids.update(e.id for e in entries)  # before any await, so no other path sends them again
        spoken = [e for e in entries if self.spoken(e.in_briefing)]
        if not spoken:
            turn.notes.append(" / ".join(e.say for e in entries))
            turn.sent_count += 1
            for e in entries:
                await self.cue_message(turn.index, self.room.new_id(), e.topic, keyword(e.say), False)
            return None
        clips = [catalog_audio.get(self.case.id, {}).get(e.id) for e in spoken]
        pcm = GAP_PCM.join(clips) if all(clips) else None  # a clip is missing: speak the whole cue live
        h = self.new_cue(turn.index, ". ".join(e.say for e in spoken), early=early)
        if h is None:
            turn.suppressed = True
            return None
        h.classified_at = max(p.done_at for p in parts)
        h.call_ms = max(p.call_ms or 0 for p in parts)
        turn.hints.append(h)
        turn.sent_count += 1
        first = True
        for e in entries:
            own = e in spoken and first
            first = first and not own
            await self.cue_message(turn.index, h.id if own else self.room.new_id(), e.topic, keyword(e.say), e in spoken)
        h.sent_at = time.perf_counter()
        self.spawn(self.play_stored(h, pcm) if pcm else self.speak(h))
        if early:
            log(f"turn {turn.index} FAST cue: {h.text}")
        return h

    # ---- one turn at EndOfTurn: the parts' results (LLM if no catalog hit) -> cue -> audio -> latency row ----

    async def run_turn(self, turn: Turn, final: list[Part], turns: list[dict], facts: list[str], t0: float, eot_delay):
        idx = turn.index
        first = {}
        llm_task, llm_name = None, None
        on_first = lambda: first.setdefault("ms", since_ms(t0))
        if not any(p.hit() for p in final):  # a catalog hit is already known: the LLM is not needed
            llm_name = "cerebras" if self.cerebras is not None else "haiku"
            ask = hints.get_hint_cerebras(self.cerebras, self.case, turns, facts, on_first_token=on_first) if self.cerebras \
                else hints.get_hint(self.llm, self.case, turns, facts, on_first_token=on_first)
            llm_task = self.spawn(ask)
            llm_task.add_done_callback(lambda t: t.cancelled() or t.exception())  # an unawaited error must not hit the log
        if final:
            await asyncio.wait([p.task for p in final])
        classified_at = time.perf_counter()
        hits = []  # catalog entries of this transcript in spoken order, each once
        for p in final:
            if p.hit() and p.match.entry not in hits:
                hits.append(p.match.entry)
        res, text = None, None
        if hits:  # catalog: the stored cues win, the LLM's text is not needed
            if llm_task:
                llm_task.cancel()
            role, path = "doctor", "catalog"  # also when Flux merged a patient answer into this turn
            self.set_role(idx, role)
            todo = [e for e in hits if e.id not in turn.sent_ids]  # fast hints already went out
            if todo:
                h = await self.send_cue(turn, todo, [p for p in final if p.hit() and p.match.entry in todo])
                if h:
                    h.classified_at = max(classified_at, t0)  # usable once all parts were in, not before EndOfTurn
                text = ". ".join(e.say for e in todo if self.spoken(e.in_briefing)) or None
        else:
            try:
                res = await llm_task
            except Exception as e:
                return await self.error(f"LLM error ({llm_name}): {err_text(e)}")
            role, path, text = ("doctor" if idx == 0 else res.role), "llm", res.hint
            if final and all(p.match and p.match.choice == catalog.NOT_QUESTION and p.match.confidence >= NOT_QUESTION_SURE
                             for p in final):
                text = None  # classifier is sure nobody asked the patient anything: the LLM only labels the role
            self.set_role(idx, role)
            if role == "patient":
                self.spawn(self.rate_role_play(idx))  # own task: the cue path never waits for it
            if text and not self.spoken(res.in_briefing):  # role brief fact: key words on screen only, no audio
                turn.notes.append(text)
                turn.sent_count += 1
                await self.cue_message(idx, self.room.new_id(), res.topic, keyword(text), False)
                text = None
            if text:
                h = self.new_cue(idx, text)
                turn.suppressed = h is None
                if h:
                    h.classified_at = max(classified_at, t0)
                    h.call_ms = max((p.call_ms or 0 for p in final), default=None)
                    turn.hints.append(h)
                    turn.sent_count += 1
                    if not res.in_briefing:
                        self.invented_facts.append(text)  # prepared answers are in the list from the start
                    await self.cue_message(idx, h.id, res.topic, keyword(text), True)
                    h.sent_at = time.perf_counter()
                    self.spawn(self.speak(h))
        await self.log_row(turn, final, turns, hits, res, role, path, text, first, classified_at, t0, eot_delay, llm_name)

    async def log_row(self, turn, final, turns, hits, res, role, path, text, first, classified_at, t0, eot_delay, llm_name):
        idx = turn.index
        h = turn.hints[0] if turn.hints else None  # the row has the timings of the turn's first spoken cue
        if h:
            try:
                await asyncio.wait_for(h.first_audio.wait(), PLAYBACK_WAIT_S)
                if self.room.has("patient"):
                    await asyncio.wait_for(h.played.wait(), PLAYBACK_WAIT_S)
            except asyncio.TimeoutError:
                pass
        playback = ms_after(t0, h.played_at) if h else None
        if playback is not None and h.client_delay_ms is not None:
            playback = round(ms_after(t0, h.forwarded_at) + h.client_delay_ms)  # the phone's own number is more exact
        classifier_ms = ms_after(t0, h.classified_at) if h else (max(0, ms_after(t0, classified_at)) if final else None)
        last = final[-1].match if final and final[-1].match else None
        row = {
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "session_id": self.room.session_id, "mode": "partner",
            "hint_id": h.id if h else None, "turn_index": idx, "turn_text": turns[-1]["text"],
            "role": role, "hint": h.text if h else text,
            "screen_note": turn.notes[0] if turn.notes else None, "path": path, "early": bool(h and h.early),
            "suppressed": turn.suppressed, "hint_count": turn.sent_count, "llm": llm_name if path == "llm" else None,
            "speech_end_to_audio_ms": eot_delay + playback if eot_delay is not None and playback is not None else None,
            "eager_lead_ms": -ms_after(t0, turn.eager_at) if turn.eager_at else None,
            "classifier_ms": classifier_ms,
            "classifier_call_ms": h.call_ms if h else max((p.call_ms or 0 for p in final), default=None),
            "classify_calls": turn.calls,
            "catalog_id": "+".join(e.id for e in hits) or None,
            "classifier_confidence": min(p.match.confidence for p in final if p.hit()) if hits else (last.confidence if last else None),
            "parts": [{"text": p.text, "choice": p.match.choice if p.match else None,
                       "confidence": p.match.confidence if p.match else None, "call_ms": p.call_ms,
                       "start_ms": ms_after(t0, p.started_at), "done_ms": ms_after(t0, p.done_at)} for p in final],
            "flux_eot_delay_ms": eot_delay,
            "llm_first_token_ms": None if hits else first.get("ms"),
            "hint_text_sent_ms": ms_after(t0, h.sent_at) if h else None,
            "tts_first_byte_ms": ms_after(t0, h.tts_first_byte_at) if h else None,
            "audio_forwarded_ms": ms_after(t0, h.forwarded_at) if h else None,
            "playback_start_ms": playback,
            "llm_input_tokens": res.input_tokens if res else None,
            "llm_cache_read_tokens": res.cache_read_tokens if res else None,
        }
        write_row(row)
        kind = "early" if row["early"] else "SUPPRESSED" if turn.suppressed else path
        shown = " + ".join(x.text for x in turn.hints) or (f"screen: {turn.notes[0]}" if turn.notes else "NO_HINT")
        log(f"turn {idx} {role:7} {kind:7} s2a={row['speech_end_to_audio_ms']} eot={eot_delay} "
            f"lead={row['eager_lead_ms']} cls={classifier_ms} call={row['classifier_call_ms']} calls={turn.calls} "
            f"llm={row['llm_first_token_ms']} tts={row['tts_first_byte_ms']} fwd={row['audio_forwarded_ms']} play={playback} "
            f"| {shown}{' [' + row['catalog_id'] + ']' if hits else ''}")

    def set_role(self, idx: int, role: str):
        self.turns[idx - self.turns[0]["index"]]["role"] = role
        self.room.store.set_turn_role(self.room.session_id, "live", idx, role)
        self.room.turn_changed(idx)

    async def rate_role_play(self, idx: int):
        """Rates the patient's acting up to turn idx and sends the average of all ratings, so the scale moves slowly."""
        turns = [dict(t) for t in self.turns if t["index"] <= idx]
        cues_given = self.invented_facts[len(self.case.prepared_facts):]
        try:
            score = await role_score.rate(self.llm, self.case, turns, cues_given)
        except Exception as e:
            return log(f"role score failed (turn {idx}): {err_text(e)}")  # the scale just keeps its value
        if score is None:
            return
        self.role_scores[idx] = score
        average = round(sum(self.role_scores.values()) / len(self.role_scores))
        log(f"turn {idx} role score {score}, average {average}")
        await self.room.set_role_score(average)

    @staticmethod
    def spoken(in_briefing: bool) -> bool:
        return not in_briefing or SPEAK_BRIEFING

    def new_cue(self, idx: int, text: str, early=False) -> Cue | None:
        """Registers a cue; None if the same cue went out less than DUPLICATE_WINDOW_S ago.
        No await in here, so the duplicate check and the update of last_cue cannot interleave."""
        now = time.perf_counter()
        if self.last_cue and self.last_cue[0] == text and now - self.last_cue[1] < DUPLICATE_WINDOW_S:
            log(f"turn {idx} duplicate cue suppressed: {text}")
            return None
        self.last_cue = (text, now)
        h = Cue(self.room.new_id(), idx, text, room=self.room, early=early)
        self.hints[h.id] = h
        return h

    async def classify(self, turns: list[dict]):
        """Returns (Match or None, call ms). None means: use the LLM path."""
        if not self.oai:
            return None, None
        t = time.perf_counter()
        try:
            match = await catalog.classify(self.oai, self.case, turns)
            return match, since_ms(t)
        except Exception as e:
            msg = f"Classifier error, using the LLM: {err_text(e)}"
            if self.classify_error_sent:
                log(msg)
            else:
                self.classify_error_sent = True
                await self.error(msg)
            return None, None

    async def play_stored(self, h: Cue, pcm: bytes):
        async with self.tts.lock:
            await self.tts.stop_current()
            h.tts_first_byte_at = time.perf_counter()
            h.audio_bytes = len(pcm)
            await self.room.send("patient", {"type": "audio_start", "audioId": h.id, "kind": "cue", "sampleRate": SAMPLE_RATE_OUT})
            await self.room.send("patient", pcm[:AUDIO_CHUNK])
            h.forwarded_at = time.perf_counter()
            h.first_audio.set()
            for i in range(AUDIO_CHUNK, len(pcm), AUDIO_CHUNK):
                await self.room.send("patient", pcm[i:i + AUDIO_CHUNK])
            await self.room.send("patient", {"type": "audio_end", "audioId": h.id})

    async def speak(self, h: Cue):
        async with self.tts.lock:
            try:
                await self.tts.ensure()
                await self.tts.begin(h)
                await self.tts.say(h.text)
                await self.tts.finish(h)
            except Exception as e:
                await self.error(f"Deepgram TTS error: {e}")


def write_row(row: dict):
    LOG_FILE.parent.mkdir(exist_ok=True)
    with LOG_FILE.open("a") as f:
        f.write(json.dumps(row) + "\n")
