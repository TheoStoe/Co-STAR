"""One Room per session: up to two phones, the phase, and the pipeline that listens to the recording phone's mic."""
import asyncio
import json
from datetime import datetime, timezone

from app.voice.ai_patient import AiPatient
from app.voice.common import log
from app.voice.cues import CueSession
from app.voice.debrief import DebriefListener

ROLES = ("patient", "doctor")
CLOSE_REPLACED = 4001  # a newer socket of the same role took over


def _ts(iso: str | None) -> float | None:
    if not iso:
        return None
    t = datetime.fromisoformat(iso)
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp()


def live_transcript(turns: list[dict]) -> list[dict]:
    """Stored live turns as TranscriptTurn, with rest.transcript's rule: no role -> the other role than the turn before (doctor first)."""
    out, previous = [], None
    for t in turns:
        speaker = t["role"] or ("patient" if previous == "doctor" else "doctor")
        out.append({"id": t["index"], "speaker": speaker, "seconds": int(t["atSeconds"] or 0), "text": t["text"]})
        previous = speaker
    return out


class Phone:
    def __init__(self, ws):
        self.ws = ws
        self.lock = asyncio.Lock()  # audio_start, frames and audio_end must not interleave with other sends

    async def send(self, msg):
        async with self.lock:
            try:
                if isinstance(msg, bytes):
                    await self.ws.send_bytes(msg)
                else:
                    await self.ws.send_text(json.dumps(msg))
            except Exception:
                pass  # the phone is gone; its receive loop cleans up


class Room:
    def __init__(self, row, case, store, scoring, pipelines: dict | None = None):
        self.session_id = row.id
        self.mode = row.mode
        self.case = case
        self.store = store
        self.scoring = scoring
        self.phase = row.phase
        self.recorder = "doctor"  # API.md: the doctor phone is the only microphone in every session
        self.live_started = _ts(row.live_started_at)
        self.live_ended = _ts(row.live_ended_at)
        self.phones: dict[str, Phone] = {}
        self.pipeline = None  # CueSession / AiPatient in live, DebriefListener in debrief
        self.make = pipelines or {"partner": CueSession, "ai": AiPatient, "debrief": DebriefListener}
        self.next_id = 1
        self.role_score: int | None = None  # partner sessions: how well the patient student plays the role, 0-100
        self.lock = asyncio.Lock()  # phase changes one at a time
        self.turn_lock = asyncio.Lock()  # turn messages read the store and send in order, so a newer role always lands last
        self.tasks: set[asyncio.Task] = set()

    def spawn(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    def new_id(self) -> int:
        """Ids for cues and audio of this session (a spoken cue's audioId is its cue id)."""
        n, self.next_id = self.next_id, self.next_id + 1
        return n

    # ---- phones ----

    def has(self, role: str) -> bool:
        return role in self.phones

    def peer_joined(self, role: str) -> bool:
        return self.mode == "ai" or self.has("doctor" if role == "patient" else "patient")

    def live_seconds(self, at: float | None = None) -> float:
        """Seconds since start_live at wall time `at` (now by default), frozen at end_live."""
        if self.live_started is None:
            return 0.0
        end = at if at is not None else (self.live_ended or datetime.now(timezone.utc).timestamp())
        return round(max(0.0, end - self.live_started), 1)

    def debrief_seconds(self) -> float:
        return round(max(0.0, datetime.now(timezone.utc).timestamp() - (self.live_ended or 0)), 1) if self.live_ended else 0.0

    def state(self, role: str) -> dict:
        return {"type": "state", "phase": self.phase, "peerJoined": self.peer_joined(role), "liveSeconds": int(self.live_seconds())}

    async def send(self, role: str, msg):
        phone = self.phones.get(role)
        if phone:
            await phone.send(msg)

    async def broadcast(self, msg):
        for role in list(self.phones):
            await self.send(role, msg)

    async def send_state(self):
        for role in list(self.phones):
            await self.send(role, self.state(role))

    async def join(self, role: str, ws):
        old = self.phones.get(role)
        self.phones[role] = Phone(ws)
        if old:
            try:
                await old.ws.close(code=CLOSE_REPLACED)
            except Exception:
                pass
        log(f"[{self.session_id}] {role} connected{' (replaced old socket)' if old else ''}")
        await self.send_state()
        if role == "patient" and self.role_score is not None and self.phase == "live":
            await self.send(role, {"type": "role_score", "score": self.role_score})  # a patient phone that reconnects
        if role == "doctor":
            await self.send_turns()  # a doctor phone that reconnects during live gets the transcript so far

    async def leave(self, role: str, ws):
        phone = self.phones.get(role)
        if phone is None or phone.ws is not ws:
            return  # an old socket that was replaced
        del self.phones[role]
        log(f"[{self.session_id}] {role} disconnected")
        if role == self.recorder and self.pipeline:
            await self.pipeline.pause()
        await self.send_state()

    async def set_role_score(self, score: int):
        self.role_score = score
        await self.send("patient", {"type": "role_score", "score": score})

    # ---- live transcript for the doctor phone ----

    def turn_changed(self, index: int):
        """A pipeline stored a live turn or set its role. Sync like the store calls it follows; the send runs as a task."""
        self.spawn(self.send_turns(index))

    async def send_turns(self, since: int = 0):
        """Live turns from `since` on as `turn` messages; later turns go too, since a role can change their fallback speaker."""
        async with self.turn_lock:
            if self.phase != "live" or not self.has("doctor"):
                return
            for t in live_transcript(self.store.get_turns(self.session_id, "live")):
                if t["id"] >= since:
                    await self.send("doctor", {"type": "turn", **t})

    # ---- messages ----

    async def on_audio(self, role: str, data: bytes):
        if role != self.recorder or self.phase not in ("live", "debrief"):
            return  # API.md: binary frames from the other phone are ignored
        await self.ensure_pipeline().audio(data)

    async def on_text(self, role: str, m: dict):
        kind = m.get("type")
        if kind == "start_live":
            await self.start_live(role)
        elif kind == "end_live":
            await self.end_live(role)
        elif kind == "end_debrief":
            await self.end_debrief(role)
        elif kind == "topic":
            await self.tick_topic(m.get("id"), bool(m.get("isDone")), source=role)
        elif kind == "playback_started":
            if self.pipeline:
                self.pipeline.playback_started(m)
        else:
            await self.send(role, {"type": "error", "message": f"unknown message type {kind!r}"})

    async def start_live(self, role: str):
        if role != self.recorder:
            return await self.send(role, {"type": "error", "message": f"start_live comes from the {self.recorder} phone"})
        async with self.lock:
            if self.phase == "waiting":
                await self.set_phase("live")
            if self.phase == "live":
                self.ensure_pipeline()
            else:
                await self.send(role, self.state(role))  # late or repeated start_live: just tell the phase

    async def end_live(self, role: str):
        async with self.lock:
            if self.phase != "live":
                return await self.send(role, self.state(role))  # both students may tap End
            await self.set_phase("debrief")
            self.scoring.on_live_ended(self.session_id)
            self.ensure_pipeline()

    async def end_debrief(self, role: str):
        async with self.lock:
            if self.phase != "debrief":
                return await self.send(role, self.state(role))
            await self.set_phase("finished")
            self.scoring.on_debrief_ended(self.session_id)

    async def tick_topic(self, topic_id, done: bool, source: str | None):
        """A topic ticked by a phone (forwarded to the other phone) or by the listener (source None: to both)."""
        if topic_id not in {t["id"] for t in self.case.debrief_topics}:
            if source:
                await self.send(source, {"type": "error", "message": f"unknown topic {topic_id!r}"})
            return
        self.store.set_topic_done(self.session_id, topic_id, done)
        msg = {"type": "topic", "id": topic_id, "isDone": done}
        for role in list(self.phones):
            if role != source:
                await self.send(role, msg)

    async def set_phase(self, phase: str):
        self.store.set_phase(self.session_id, phase)
        self.phase = phase
        row = self.store.get_session(self.session_id)
        if row:
            self.live_started, self.live_ended = _ts(row.live_started_at), _ts(row.live_ended_at)
        old, self.pipeline = self.pipeline, None
        if old:
            self.spawn(old.close())
        log(f"[{self.session_id}] phase {phase}")
        await self.send_state()

    def ensure_pipeline(self):
        if self.pipeline is None and self.phase in ("live", "debrief"):
            self.pipeline = self.make[self.mode if self.phase == "live" else "debrief"](self)
            self.spawn(self.pipeline.start())
        return self.pipeline

    async def close(self):
        old, self.pipeline = self.pipeline, None
        if old:
            await old.close()
