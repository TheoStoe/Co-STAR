"""Debrief listener: the recording phone's mic -> a fresh Flux stream -> after each turn an LLM ticks the debrief topics the students covered."""
import asyncio
import re

import anthropic
import openai

from app.voice import hints
from app.voice.common import err_text, key, log, since_ms
from app.voice.stt import Flux

MAX_TOKENS = 40
TRANSCRIPT_TURNS = 30  # the debrief is short; this keeps the prompt small if it is not

# What "covered" means per topic id; the topic name is the fallback for other ids.
MEANING = {
    "felt": "at least one student says how the role-play felt: to them as doctor or patient, or how the patient felt "
            "(nervous, rushed, comfortable, not listened to).",
    "missed": "they name at least one concrete part of the history that was missed, forgotten or not asked well "
              "(\"you never asked about smoking\", \"I forgot the family history\").",
    "next": "they say at least one concrete thing to do differently or better next time.",
}

SYSTEM_PROMPT = """Two medical students just finished a role-play of a history-taking consultation: one played the doctor, the other the patient {situation}. Now they talk about it together, and a microphone transcribes the debrief without saying who spoke. You track which debrief topics they have already covered.

Be strict. A topic is covered only when the students really talked about it, with at least one real statement on it. Announcing a topic ("let's talk about what we missed"), reading out its name, a question nobody answered yet, or a vague "it was fine" does not count.

Answer with exactly one line: "COVERED:" followed by the ids of the open topics that are now covered, separated by commas, or "COVERED: none"."""


def build_user_message(open_topics: list[dict], turns: list[str]) -> str:
    topics = "\n".join(f"- {t['id']} ({t['name']}): covered when {MEANING.get(t['id'], 'they really discussed: ' + t['name'])}"
                       for t in open_topics)
    transcript = "\n".join(f"- {x}" for x in turns[-TRANSCRIPT_TURNS:])
    return f"Open topics:\n{topics}\n\nDebrief transcript so far:\n{transcript}\n\nWhich open topics are now covered?"


def parse_covered(raw: str, open_ids: set[str]) -> list[str]:
    line = next((ln for ln in (raw or "").splitlines() if re.match(r"\W*covered\b", ln, re.I)), "")
    words = re.findall(r"[a-z_]+", line.lower().split(":", 1)[-1])
    return [w for w in dict.fromkeys(words) if w in open_ids]


class DebriefListener:
    def __init__(self, room):
        self.room = room
        self.case = room.case
        self.flux: Flux | None = None
        self.tasks: set[asyncio.Task] = set()
        self.closed = False
        self.check_lock = asyncio.Lock()
        self.llm = anthropic.AsyncAnthropic(api_key=key("ANTHROPIC_API_KEY") or None)
        cer_key = key("CEREBRAS_API_KEY")
        self.cerebras = openai.AsyncOpenAI(base_url=hints.CEREBRAS_URL, api_key=cer_key, timeout=5, max_retries=0) if cer_key else None
        self.system = SYSTEM_PROMPT.format(situation=self.case.situation)
        self.turns: list[dict] = [{"index": t["index"], "text": t["text"]}
                                  for t in room.store.get_turns(room.session_id, "debrief")]

    def spawn(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    async def error(self, message: str):
        log(f"error [{self.room.session_id}]: {message}")
        await self.room.broadcast({"type": "error", "message": message})

    async def start(self):
        self.open_flux()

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

    async def close(self):
        self.closed = True
        await self.pause()
        for task in list(self.tasks):
            task.cancel()

    def playback_started(self, m: dict):
        pass

    async def on_turn(self, m: dict, t0: float):
        text = (m.get("transcript") or "").strip()
        if m.get("event") != "EndOfTurn" or not text:
            return
        idx = self.turns[-1]["index"] + 1 if self.turns else 0
        self.turns.append({"index": idx, "text": text})
        self.room.store.add_turn(self.room.session_id, "debrief", idx, None, text, self.room.debrief_seconds())
        log(f"DEBRIEF {idx}: {text}")
        self.spawn(self.check(t0))

    async def check(self, t0: float):
        async with self.check_lock:  # one call at a time; each sees the topics the previous one ticked
            open_topics = [t for t in self.room.store.get_topics(self.room.session_id) if not t["isDone"]]
            if not open_topics:
                return
            user = build_user_message(open_topics, [t["text"] for t in self.turns])
            try:
                raw, llm = await self.ask(user)
            except Exception as e:
                return await self.error(f"Debrief listener error: {err_text(e)}")
            covered = parse_covered(raw, {t["id"] for t in open_topics})
            log(f"debrief check [{llm}] {since_ms(t0)} ms: {raw.strip()!r} -> {covered}")
            for topic_id in covered:
                await self.room.tick_topic(topic_id, True, source=None)

    async def ask(self, user: str) -> tuple[str, str]:
        if self.cerebras is not None:
            try:
                res = await self.cerebras.chat.completions.create(
                    model=hints.CEREBRAS_MODEL, max_completion_tokens=MAX_TOKENS, reasoning_effort="none",
                    messages=[{"role": "system", "content": self.system}, {"role": "user", "content": user}])
                return res.choices[0].message.content or "", "cerebras"
            except Exception as e:
                log(f"cerebras failed, using haiku: {err_text(e)}")
        msg = await self.llm.messages.create(
            model=hints.MODEL, max_tokens=MAX_TOKENS,
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            thinking={"type": "disabled"}, output_config={"effort": "low"})
        if msg.stop_reason == "refusal":
            return "", "haiku"
        return "".join(b.text for b in msg.content if b.type == "text"), "haiku"
