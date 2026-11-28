"""Live patient hint server: page mic -> Deepgram Flux -> catalog classifier or Haiku hint -> audio -> earbud.

Run: .venv/bin/python server.py, then open http://localhost:8000. Protocol and latency row: see the contract.
"""
import asyncio
import json
import os
import re
import ssl
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import anthropic
import openai
import uvicorn
from dotenv import dotenv_values, load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from websockets.asyncio.client import connect as ws_connect
from websockets.exceptions import ConnectionClosed
from websockets.protocol import State

import catalog
import hints

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE / ".env"
load_dotenv(ENV_FILE)
STT_URL = os.getenv("DEEPGRAM_STT_URL", "wss://api.deepgram.com/v2/listen")
TTS_URL = os.getenv("DEEPGRAM_TTS_URL", "wss://api.deepgram.com/v1/speak")
TTS_MODEL = os.getenv("DEEPGRAM_TTS_MODEL", "aura-2-thalia-en")
EOT_THRESHOLD = 0.6  # default 0.7; lower ends a turn sooner, so two people who answer fast are merged into one turn less often
EAGER_EOT_THRESHOLD = 0.4  # EagerEndOfTurn is where a trailing question without "?" gets classified
FAST_HINT_CONFIDENCE = 0.9  # "Fast hints": a sentence hit this sure goes out before EndOfTurn (it cannot be taken back)
MAX_CLASSIFY_IN_FLIGHT = 4  # per turn; more sentences wait for a free slot
MIN_REST_WORDS = 2  # a rest after the last "?" shorter than this ("Okay.", "Yes.") is not a question
NOT_QUESTION_SURE = 0.8  # all parts this sure "not a question": Haiku only labels the role
GAP_PCM = b"\x00\x00" * 6000  # 250 ms of 24 kHz silence between the parts of a combined cue
DUPLICATE_WINDOW_S = 10.0  # seen live: one question split into two turns gave the same cue twice
STT_QUERY = f"?model=flux-general-en&encoding=linear16&sample_rate=16000&eot_threshold={EOT_THRESHOLD}&eager_eot_threshold={EAGER_EOT_THRESHOLD}"
TTS_QUERY = f"?model={TTS_MODEL}&encoding=linear16&sample_rate=24000&speed={catalog.TTS_SPEED}"  # same pace as the stored clips
LOG_FILE = HERE / "logs" / "latency.jsonl"
BYTES_PER_SEC = 32000  # 16 kHz, 16-bit, mono
PLAYBACK_WAIT_S = 5.0
CLASSIFY_TIMEOUT_S = 3.0  # a hung classifier must not hold back the Haiku fallback
AUDIO_CHUNK = 9600  # 200 ms of 24 kHz s16le

catalog_audio: dict[str, bytes] | None = None  # entry id -> PCM, loaded once per process at the first start
catalog_audio_lock = asyncio.Lock()

try:
    import truststore  # comes with anthropic; python.org builds ship no CA file, so wss:// fails without it
    SSL_CTX = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
except ImportError:
    SSL_CTX = ssl.create_default_context()


def key(name: str) -> str:
    # Re-read .env so keys added after server start work without a restart.
    return os.getenv(name) or dotenv_values(ENV_FILE).get(name) or ""


def err_text(e: Exception) -> str:
    # OpenAI's 401 message echoes part of the key; keep it off the page and the console.
    return re.sub(r"sk-\S+", "sk-…", str(e))[:200]


def since_ms(t0: float) -> int:
    return round((time.perf_counter() - t0) * 1000)


def ms_after(t0: float, at: float | None) -> int | None:
    return None if at is None else round((at - t0) * 1000)


def norm(text: str) -> str:
    # Interim and final sentence count as the same if only case, spacing or punctuation differ.
    return " ".join(re.sub(r"[^\w\s]", "", text.lower()).split())


AND_QUESTION = re.compile(r",?\s+and\s+(?=(?:when|what|where|who|how|why|do|does|did|have|has|had|are|is|any|can)\b)", re.I)


def sentences(text: str) -> list[str]:
    out = []
    for s in re.split(r"(?<=[.?!])\s+", text.strip()):  # "3.5" stays whole: no space after the dot
        if s.endswith("?"):  # Flux writes two questions asked in one breath as "..., and when ...?": judge each alone
            out += [p if p.endswith("?") else p + "?" for p in AND_QUESTION.split(s) if p]
        elif s:
            out.append(s)
    return out


@dataclass
class Hint:
    id: int
    turn_index: int
    text: str  # spoken words; the duplicate guard compares these
    show: str  # screen text, may hold several "Label: value" lines
    early: bool = False  # fast hint, sent before EndOfTurn
    # Absolute perf_counter times: an early cue exists before its t0, so ms are computed when the row is built.
    classified_at: float | None = None
    call_ms: int | None = None
    sent_at: float | None = None
    tts_first_byte_at: float | None = None
    forwarded_at: float | None = None  # audio_start + first chunk forwarded to the client
    client_delay_ms: float | None = None
    output_latency_ms: float | None = None
    first_audio: asyncio.Event = field(default_factory=asyncio.Event)
    played: asyncio.Event = field(default_factory=asyncio.Event)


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
    parts: dict[str, Part] = field(default_factory=dict)  # by normalised sentence: interim text can be revised
    latest: set[str] = field(default_factory=set)  # part keys in the newest transcript
    slots: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(MAX_CLASSIFY_IN_FLIGHT))
    calls: int = 0  # classify calls started (cost)
    eager_at: float | None = None
    ended: bool = False  # EndOfTurn arrived: no more fast hints, run_turn sends the rest
    sent_ids: set[str] = field(default_factory=set)  # catalog entries already sent for this turn
    hints: list[Hint] = field(default_factory=list)  # spoken cues sent for this turn, in order
    notes: list[str] = field(default_factory=list)  # screen texts of screen-only hints
    sent_count: int = 0  # hint messages (spoken and screen-only)
    suppressed: bool = False  # a cue of this turn was a duplicate and not sent


class Session:
    def __init__(self, ws: WebSocket):
        self.ws = ws
        self.send_lock = asyncio.Lock()
        self.tts_lock = asyncio.Lock()
        self.running = False
        self.flux = None
        self.tts = None
        self.llm = None
        self.oai = None  # None = classifier off, Haiku only
        self.speak_briefing = False  # testing toggle: also speak hints the briefing answers
        self.fast_hints = False  # send a sure catalog hit before EndOfTurn
        self.cerebras_llm = True  # hints outside the catalog: Cerebras Qwen (fast) instead of Claude Haiku
        self.cerebras = None
        self.tasks: set[asyncio.Task] = set()
        self.reset()

    def reset(self):
        self.turns: list[dict] = []
        self.invented_facts: list[str] = list(catalog.PREPARED_FACTS)  # Haiku stays consistent with the catalog
        self.classify_error_sent = False
        self.hints: dict[int, Hint] = {}
        self.next_hint_id = 1
        self.audio_bytes = 0
        self.tts_hint: Hint | None = None  # hint whose audio the TTS socket is producing now
        self.tts_discard = False  # True between our Clear and Deepgram's Cleared
        self.cur: Turn | None = None  # turn in progress, until its EndOfTurn
        self.last_cue: tuple[str, float] | None = None  # (text, perf_counter) of the last cue sent

    def spawn(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    async def send(self, msg):
        async with self.send_lock:
            try:
                if isinstance(msg, bytes):
                    await self.ws.send_bytes(msg)
                else:
                    await self.ws.send_text(json.dumps(msg))
            except Exception:
                pass  # client is gone; the receive loop will clean up

    async def error(self, message: str):
        print(f"error: {message}", flush=True)
        await self.send({"type": "error", "message": message})

    def dg_connect(self, url: str):
        return ws_connect(url, additional_headers={"Authorization": f"Token {key('DEEPGRAM_API_KEY')}"},
                          ssl=SSL_CTX if url.startswith("wss:") else None)

    # ---- session control ----

    async def start(self):
        await self.stop(notify=False)
        missing = [n for n in ("DEEPGRAM_API_KEY", "ANTHROPIC_API_KEY") if not key(n)]
        if missing:
            return await self.error(f"Missing {' and '.join(missing)} in .env")
        self.reset()
        self.llm = anthropic.AsyncAnthropic(api_key=key("ANTHROPIC_API_KEY"))
        cer_key = key("CEREBRAS_API_KEY")
        self.cerebras = openai.AsyncOpenAI(base_url=hints.CEREBRAS_URL, api_key=cer_key, timeout=5, max_retries=0) if cer_key else None
        oai_key = key("OPENAI_API_KEY")
        self.oai = openai.AsyncOpenAI(api_key=oai_key, timeout=CLASSIFY_TIMEOUT_S, max_retries=0) if oai_key else None
        if self.oai:
            self.spawn(self.warm_classifier())  # the first call on a new connection is slow
        await self.load_catalog_audio()
        flux, tts = await asyncio.gather(
            self.dg_connect(STT_URL + STT_QUERY),
            self.tts_connect(), return_exceptions=True)
        if isinstance(flux, BaseException):
            if not isinstance(tts, BaseException):
                await self.close_tts()
            return await self.error(f"Could not connect to Deepgram Flux: {flux}")
        if isinstance(tts, BaseException):
            await self.error(f"Could not connect to Deepgram TTS (will retry on next hint): {tts}")
        self.flux = flux
        self.running = True
        self.spawn(self.flux_reader(flux))
        await self.send({"type": "status", "state": "listening"})
        if not self.oai:
            await self.error("OPENAI_API_KEY missing in .env: the catalog classifier is off, all hints come from Haiku")

    async def load_catalog_audio(self):
        global catalog_audio
        async with catalog_audio_lock:
            if catalog_audio is not None:
                return
            await self.send({"type": "status", "state": "preparing"})
            try:
                catalog_audio = await catalog.load_audio(key("DEEPGRAM_API_KEY"))
            except Exception as e:  # catalog hints then fall back to live TTS; next start retries
                await self.error(f"Could not prepare catalog audio: {err_text(e)}")

    async def warm_classifier(self):
        try:
            await catalog.classify(self.oai, [{"index": 0, "role": None, "text": "Hello."}])
        except Exception as e:
            print(f"classifier warm-up failed: {err_text(e)}", flush=True)

    async def stop(self, notify=True):
        self.running = False
        flux, self.flux = self.flux, None
        if flux:
            try:
                await flux.send(json.dumps({"type": "CloseStream"}))
                await flux.close()
            except Exception:
                pass
        await self.close_tts()
        for task in list(self.tasks):
            task.cancel()
        self.cur = None
        if notify:
            await self.send({"type": "status", "state": "stopped"})

    async def close_tts(self):
        tts, self.tts = self.tts, None
        if tts:
            try:
                await tts.send(json.dumps({"type": "Close"}))
                await tts.close()
            except Exception:
                pass

    async def audio(self, data: bytes):
        if not self.running or self.flux is None:
            return
        try:
            await self.flux.send(data)
            self.audio_bytes += len(data)
        except ConnectionClosed:
            pass  # flux_reader reports the drop

    def playback_started(self, m: dict):
        h = self.hints.get(m.get("hint_id"))
        if h:
            h.client_delay_ms = m.get("client_delay_ms")
            h.output_latency_ms = m.get("output_latency_ms")
            h.played.set()

    # ---- speech to text ----

    async def flux_reader(self, flux):
        try:
            async for raw in flux:
                t0 = time.perf_counter()
                if isinstance(raw, bytes):
                    continue
                m = json.loads(raw)
                kind = m.get("type")
                if kind == "Error":
                    await self.error(f"Deepgram STT error: {m.get('code')} {m.get('description')}")
                elif kind == "Warning":
                    print(f"flux warning: {m.get('code')} {m.get('description')}")
                elif kind == "TurnInfo":
                    event = m.get("event")
                    text = (m.get("transcript") or "").strip()
                    if event in ("EagerEndOfTurn", "TurnResumed"):
                        print(f"turn {len(self.turns)} {'eager' if event == 'EagerEndOfTurn' else 'resumed'}: {text}", flush=True)
                    if not text:
                        continue
                    if event == "EndOfTurn":
                        await self.end_of_turn(m, text, t0)
                        continue
                    self.observe(text, event)
                    # StartOfTurn, Update, EagerEndOfTurn and TurnResumed all carry the transcript so far.
                    await self.send({"type": "partial", "turn_index": len(self.turns), "text": text})
        except ConnectionClosed:
            pass
        if self.running and self.flux is flux:
            await self.error("Deepgram speech-to-text connection closed")

    async def end_of_turn(self, m: dict, text: str, t0: float):
        words = m.get("words") or []
        end = words[-1].get("end") if words else None
        if end is None:
            end = m.get("audio_window_end")
        eot_delay = round((self.audio_bytes / BYTES_PER_SEC - float(end)) * 1000) if end is not None else None
        final = self.observe(text, "EndOfTurn")
        turn, self.cur = self.cur, None
        turn.ended = True  # set before any await: a classify finishing from now on is left to run_turn
        idx = turn.index
        self.turns.append({"index": idx, "role": None, "text": text})
        snapshot = [dict(t) for t in self.turns]
        if idx == 0:
            self.turns[0]["role"] = "doctor"  # forced by the start step; later turns see it at once
        await self.send({"type": "turn", "turn_index": idx, "text": text, "role": None})
        self.spawn(self.run_turn(turn, final, snapshot, list(self.invented_facts), t0, eot_delay))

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

    async def classify_part(self, turn: Turn, key: str, p: Part):
        async with turn.slots:
            turn.calls += 1
            p.match, p.call_ms = await self.classify(p.turns)
        p.done_at = time.perf_counter()
        m = p.match
        print(f"turn {turn.index} part {'(ended) ' if turn.ended else ''}{m.choice if m else 'ERROR'} "
              f"{m.confidence if m else 0:.2f} {p.call_ms} ms | {p.text}", flush=True)
        if (self.fast_hints and not turn.ended and key in turn.latest and p.hit()
                and m.confidence >= FAST_HINT_CONFIDENCE and m.entry.id not in turn.sent_ids):
            p.sent = True
            await self.send_cue(turn, [m.entry], [p], early=True)

    async def send_cue(self, turn: Turn, entries: list, parts: list[Part], early=False) -> Hint | None:
        """One hint for catalog entries: all shown, only those that may be spoken go to the earbud."""
        turn.sent_ids.update(e.id for e in entries)  # before any await, so no other path sends them again
        ids = [e.id for e in entries]
        show = "\n\n".join(e.show for e in entries)
        spoken = [e for e in entries if self.spoken(e.in_briefing)]
        if not spoken:
            turn.notes.append(show)
            turn.sent_count += 1
            await self.send({"type": "hint", "hint_id": None, "turn_index": turn.index, "text": show, "spoken": False,
                             "catalog_ids": ids})
            return None
        clips = [(catalog_audio or {}).get(e.id) for e in spoken]
        pcm = GAP_PCM.join(clips) if all(clips) else None  # a clip is missing: speak the whole cue live
        h = self.new_cue(turn.index, ". ".join(e.say for e in spoken), show, pcm, early=early)
        if h is None:
            turn.suppressed = True
            return None
        h.classified_at = max(p.done_at for p in parts)
        h.call_ms = max(p.call_ms or 0 for p in parts)
        turn.hints.append(h)
        turn.sent_count += 1
        await self.send_note(h, ids, [e in spoken for e in entries])
        if early:
            print(f"turn {turn.index} FAST hint: {h.text} [{ids[0]}] conf={parts[0].match.confidence:.2f}", flush=True)
        return h

    # ---- one turn at EndOfTurn: the parts' results (Haiku if no catalog hit) -> note -> audio -> latency row ----

    async def run_turn(self, turn: Turn, final: list[Part], turns: list[dict], facts: list[str], t0: float, eot_delay):
        idx = turn.index
        first = {}
        llm_task, llm_name = None, None
        on_first = lambda: first.setdefault("ms", since_ms(t0))
        if not any(p.hit() for p in final):  # a catalog hit is already known: Haiku is not needed
            use_cerebras = self.cerebras_llm and self.cerebras is not None
            llm_name = "cerebras" if use_cerebras else "haiku"
            ask = hints.get_hint_cerebras(self.cerebras, turns, facts, on_first_token=on_first) if use_cerebras \
                else hints.get_hint(self.llm, turns, facts, on_first_token=on_first)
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
        if hits:  # catalog: the stored cues win, Haiku's text is not needed
            if llm_task:
                llm_task.cancel()
            role, path = "doctor", "catalog"  # also when Flux merged a patient answer into this turn
            self.turns[idx]["role"] = role
            await self.send({"type": "role", "turn_index": idx, "role": role})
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
                text = None  # classifier is sure nobody asked the patient anything (fragment, patient turn): Haiku only labels the role
            self.turns[idx]["role"] = role
            await self.send({"type": "role", "turn_index": idx, "role": role})
            if text and not self.spoken(res.in_briefing):  # briefing fact: key words on screen only, no audio
                turn.notes.append(text)
                turn.sent_count += 1
                await self.send({"type": "hint", "hint_id": None, "turn_index": idx, "text": text, "spoken": False})
                text = None
            if text:
                h = self.new_cue(idx, text, text, None)
                turn.suppressed = h is None
                if h:
                    h.classified_at = max(classified_at, t0)
                    h.call_ms = max((p.call_ms or 0 for p in final), default=None)
                    turn.hints.append(h)
                    turn.sent_count += 1
                    if not res.in_briefing:
                        self.invented_facts.append(text)  # prepared answers are in the list from the start
                    await self.send_note(h)
        suppressed = turn.suppressed
        h = turn.hints[0] if turn.hints else None  # the row has the timings of the turn's first spoken hint
        if h:
            try:
                await asyncio.wait_for(h.first_audio.wait(), PLAYBACK_WAIT_S)
                await asyncio.wait_for(h.played.wait(), PLAYBACK_WAIT_S)
            except asyncio.TimeoutError:
                pass
        playback = None
        if h and h.forwarded_at is not None and h.client_delay_ms is not None:
            playback = round(ms_after(t0, h.forwarded_at) + h.client_delay_ms)
        classifier_ms = ms_after(t0, h.classified_at) if h else (max(0, ms_after(t0, classified_at)) if final else None)
        last = final[-1].match if final and final[-1].match else None
        row = {
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "hint_id": h.id if h else None, "turn_index": idx, "turn_text": turns[-1]["text"],
            "role": role, "hint": h.text if h else text, "shown": h.show if h else None,
            "screen_note": turn.notes[0] if turn.notes else None, "path": path, "early": bool(h and h.early),
            "suppressed": suppressed, "hint_count": turn.sent_count, "fast_hints": self.fast_hints, "llm": llm_name if path == "llm" else None,
            "speech_end_to_audio_ms": eot_delay + playback if eot_delay is not None and playback is not None else None,
            "eager_lead_ms": -ms_after(t0, turn.eager_at) if turn.eager_at else None,  # last EagerEndOfTurn came this much before t0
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
            "tts_first_byte_ms": ms_after(t0, h.tts_first_byte_at) if h else None, "playback_start_ms": playback,
            "client_delay_ms": h.client_delay_ms if h else None,
            "output_latency_ms": h.output_latency_ms if h else None,
            "llm_input_tokens": res.input_tokens if res else None,
            "llm_cache_read_tokens": res.cache_read_tokens if res else None,
        }
        LOG_FILE.parent.mkdir(exist_ok=True)
        with LOG_FILE.open("a") as f:
            f.write(json.dumps(row) + "\n")
        if h:
            await self.send({"type": "latency", "row": row})
        kind = "early" if row["early"] else "SUPPRESSED" if suppressed else path
        shown = " + ".join(x.text for x in turn.hints) or (f"screen: {turn.notes[0]}" if turn.notes else "NO_HINT")
        print(f"turn {idx} {role:7} {kind:7} s2a={row['speech_end_to_audio_ms']} eot={eot_delay} "
              f"lead={row['eager_lead_ms']} cls={classifier_ms} call={row['classifier_call_ms']} calls={turn.calls} "
              f"hints={turn.sent_count} llm={row['llm_first_token_ms']} note={row['hint_text_sent_ms']} "
              f"tts={row['tts_first_byte_ms']} play={playback} "
              f"| {shown}{' [' + row['catalog_id'] + ']' if hits else ''}".replace("\n", " / "), flush=True)

    def spoken(self, in_briefing: bool) -> bool:
        return not in_briefing or self.speak_briefing

    def new_cue(self, idx: int, text: str, show: str, pcm: bytes | None, early=False) -> Hint | None:
        """Registers a cue and starts its audio (stored PCM, else live TTS); None if the same cue went out less than
        DUPLICATE_WINDOW_S ago. No await in here, so the duplicate check and the update of last_cue cannot interleave."""
        now = time.perf_counter()
        if self.last_cue and self.last_cue[0] == text and now - self.last_cue[1] < DUPLICATE_WINDOW_S:
            print(f"turn {idx} duplicate cue suppressed: {text}", flush=True)
            return None
        self.last_cue = (text, now)
        h = Hint(self.next_hint_id, idx, text, show, early=early)
        self.next_hint_id += 1
        self.hints[h.id] = h
        # Audio starts in parallel with the note; the caller's hint message still goes out first (queued on the send lock first).
        self.spawn(self.play_stored(h, pcm) if pcm else self.speak(h))
        return h

    async def send_note(self, h: Hint, catalog_ids=None, parts_spoken=None):
        await self.send({"type": "hint", "hint_id": h.id, "turn_index": h.turn_index, "text": h.show, "spoken": True,
                         "catalog_ids": catalog_ids, "parts_spoken": parts_spoken})
        h.sent_at = time.perf_counter()

    async def classify(self, turns: list[dict]):
        """Returns (Match or None, call ms). None means: use the Haiku path."""
        if not self.oai:
            return None, None
        t = time.perf_counter()
        try:
            match = await catalog.classify(self.oai, turns)
            return match, since_ms(t)
        except Exception as e:
            msg = f"Classifier error, using Haiku: {err_text(e)}"
            if self.classify_error_sent:
                print(msg, flush=True)
            else:
                self.classify_error_sent = True
                await self.error(msg)
            return None, None

    async def play_stored(self, h: Hint, pcm: bytes):
        # Holding the TTS lock keeps a newer live hint from interleaving its audio with ours.
        async with self.tts_lock:
            await self.stop_live_audio()
            h.tts_first_byte_at = time.perf_counter()
            await self.send({"type": "audio_start", "hint_id": h.id, "sample_rate": 24000})
            await self.send(pcm[:AUDIO_CHUNK])
            h.forwarded_at = time.perf_counter()
            h.first_audio.set()
            for i in range(AUDIO_CHUNK, len(pcm), AUDIO_CHUNK):
                await self.send(pcm[i:i + AUDIO_CHUNK])
            await self.send({"type": "audio_end", "hint_id": h.id})

    # ---- text to speech: one warm socket per session ----

    async def tts_connect(self):
        tts = await self.dg_connect(TTS_URL + TTS_QUERY)
        self.tts, self.tts_hint, self.tts_discard = tts, None, False
        self.spawn(self.tts_reader(tts))
        return tts

    async def speak(self, h: Hint):
        async with self.tts_lock:
            try:
                if self.tts is None or self.tts.state is not State.OPEN:
                    await self.tts_connect()  # counted in this hint's latency on purpose
                await self.stop_live_audio()
                self.tts_hint = h
                spoken = re.sub(r"(\d+)/10\b", r"\1 out of 10", h.text)  # Aura-2 reads "7/10" as "seven ten"
                await self.tts.send(json.dumps({"type": "Speak", "text": spoken}))
                await self.tts.send(json.dumps({"type": "Flush"}))
            except Exception as e:
                await self.error(f"Deepgram TTS error: {e}")

    async def stop_live_audio(self):
        """Stops the live hint audio still coming from Deepgram, if any (call with tts_lock held)."""
        old, self.tts_hint = self.tts_hint, None
        if old is None:
            return
        if self.tts is not None:
            self.tts_discard = True
            try:
                await self.tts.send(json.dumps({"type": "Clear"}))
            except ConnectionClosed:
                pass  # tts_reader handles the drop
        if old.forwarded_at is not None:
            await self.send({"type": "audio_end", "hint_id": old.id})

    async def tts_reader(self, tts):
        try:
            async for msg in tts:
                h = self.tts_hint
                if isinstance(msg, bytes):
                    if h is None or self.tts_discard:
                        continue  # audio of a cleared hint
                    if h.forwarded_at is None:
                        h.tts_first_byte_at = time.perf_counter()
                        await self.send({"type": "audio_start", "hint_id": h.id, "sample_rate": 24000})
                        await self.send(msg)
                        h.forwarded_at = time.perf_counter()
                        h.first_audio.set()
                    else:
                        await self.send(msg)
                    continue
                m = json.loads(msg)
                kind = m.get("type")
                if kind == "Cleared":
                    self.tts_discard = False
                elif kind == "Flushed" and h is not None and not self.tts_discard:
                    self.tts_hint = None
                    if h.forwarded_at is not None:
                        await self.send({"type": "audio_end", "hint_id": h.id})
                elif kind in ("Warning", "Error"):
                    await self.error(f"Deepgram TTS {kind.lower()}: {m.get('code')} {m.get('description')}")
        except ConnectionClosed:
            pass
        if self.tts is tts:  # dropped by Deepgram, not by us: next hint reconnects
            h, self.tts, self.tts_hint = self.tts_hint, None, None
            if h is not None and h.forwarded_at is not None:
                await self.send({"type": "audio_end", "hint_id": h.id})
            if self.running:
                print("tts socket closed; will reconnect on next hint")


app = FastAPI()


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    s = Session(ws)
    await s.send({"type": "ready", "briefing": hints.BRIEFING, "opening_prompt": hints.OPENING_PROMPT})
    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("bytes") is not None:
                await s.audio(msg["bytes"])
                continue
            try:
                m = json.loads(msg.get("text") or "")
            except ValueError:
                continue
            if m.get("type") in ("start", "config"):
                s.speak_briefing, s.fast_hints = bool(m.get("speak_briefing")), bool(m.get("fast_hints"))
                s.cerebras_llm = bool(m.get("cerebras_llm", True))
                print(f"speak briefing hints: {'on' if s.speak_briefing else 'off'}, "
                      f"fast hints: {'on' if s.fast_hints else 'off'}", flush=True)
            if m.get("type") == "start":
                await s.start()
            elif m.get("type") == "stop":
                await s.stop()
            elif m.get("type") == "playback_started":
                s.playback_started(m)
    except WebSocketDisconnect:
        pass
    finally:
        await s.stop(notify=False)


@app.get("/")
async def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static", check_dir=False), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
