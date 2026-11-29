"""In-memory fakes of core's store and scoring, a fake phone socket and a fake pipeline, for the voice unit tests."""
import json
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from app.cases import DEFAULT_CASE_ID, get_case


@dataclass
class Row:
    id: str
    code: str | None
    case_id: str
    mode: str
    phase: str
    patient_device: str | None
    doctor_device: str | None
    created_at: str
    live_started_at: str | None = None
    live_ended_at: str | None = None
    finished_at: str | None = None


class FakeStore:
    def __init__(self):
        self.sessions: dict[str, Row] = {}
        self.turns: dict[tuple, dict[int, dict]] = {}
        self.cues: list[dict] = []
        self.topics: dict[str, list[dict]] = {}
        self.phases: list[tuple] = []

    def add_session(self, sid="s1", mode="partner", phase="waiting", patient="dev-p", doctor="dev-d"):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.sessions[sid] = Row(sid, "123456" if mode == "partner" else None, DEFAULT_CASE_ID, mode, phase,
                                 patient if mode == "partner" else None, doctor, now)
        self.topics[sid] = [{**t, "isDone": False} for t in get_case(DEFAULT_CASE_ID).debrief_topics]
        return self.sessions[sid]

    def get_session(self, session_id):
        row = self.sessions.get(session_id)
        return replace(row) if row else None

    def set_phase(self, session_id, phase):
        row = self.sessions[session_id]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        col = {"live": "live_started_at", "debrief": "live_ended_at", "finished": "finished_at"}.get(phase)
        if col and getattr(row, col) is None:
            setattr(row, col, now)
        row.phase = phase
        self.phases.append((session_id, phase))

    def add_turn(self, session_id, phase, index, role, text, at_seconds):
        self.turns.setdefault((session_id, phase), {})[index] = {"index": index, "role": role, "text": text, "atSeconds": at_seconds}

    def set_turn_role(self, session_id, phase, index, role):
        t = self.turns.get((session_id, phase), {}).get(index)
        if t:
            t["role"] = role

    def get_turns(self, session_id, phase):
        return [dict(t) for _, t in sorted(self.turns.get((session_id, phase), {}).items())]

    def add_cue(self, session_id, turn_index, topic, keyword, spoken):
        self.cues.append({"turnIndex": turn_index, "topic": topic, "keyword": keyword, "spoken": bool(spoken)})

    def get_topics(self, session_id):
        return [dict(t) for t in self.topics.get(session_id, [])]

    def set_topic_done(self, session_id, topic_id, done):
        for t in self.topics.get(session_id, []):
            if t["id"] == topic_id:
                t["isDone"] = bool(done)


class FakeScoring:
    def __init__(self):
        self.live_ended: list[str] = []
        self.debrief_ended: list[str] = []

    def on_live_ended(self, session_id):
        self.live_ended.append(session_id)

    def on_debrief_ended(self, session_id):
        self.debrief_ended.append(session_id)


class FakeWS:
    """Stands in for a Starlette WebSocket on the sending side."""

    def __init__(self):
        self.sent: list = []  # dicts for JSON, bytes for audio
        self.closed_code: int | None = None

    async def send_text(self, text):
        self.sent.append(json.loads(text))

    async def send_bytes(self, data):
        self.sent.append(data)

    async def close(self, code=1000, reason=""):
        self.closed_code = code

    def json(self, kind=None):
        return [m for m in self.sent if isinstance(m, dict) and (kind is None or m.get("type") == kind)]

    def audio(self):
        return [m for m in self.sent if isinstance(m, bytes)]


class FakePipeline:
    made: list = []

    def __init__(self, room):
        self.room = room
        self.frames: list[bytes] = []
        self.started = self.closed = self.paused = False
        self.played: list[dict] = []
        FakePipeline.made.append(self)

    async def start(self):
        self.started = True

    async def audio(self, data):
        self.frames.append(data)

    async def pause(self):
        self.paused = True

    async def close(self):
        self.closed = True

    def playback_started(self, m):
        self.played.append(m)


class FakeRoom:
    """The parts of Room the pipelines use, recording what goes to each phone."""

    def __init__(self, store, mode="partner", sid="s1", phones=("patient", "doctor")):
        self.session_id = sid
        self.mode = mode
        self.case = get_case(DEFAULT_CASE_ID)
        self.store = store
        self.ws = {r: FakeWS() for r in phones}
        self.next_id = 1
        self.ticked: list[tuple] = []
        self.changed_turns: list[int] = []  # turn_changed calls: what the doctor phone's transcript is told

    def new_id(self):
        n, self.next_id = self.next_id, self.next_id + 1
        return n

    def has(self, role):
        return role in self.ws

    def live_seconds(self, at=None):
        return 1.5

    def debrief_seconds(self):
        return 2.5

    async def send(self, role, msg):
        if role in self.ws:
            await (self.ws[role].send_bytes(msg) if isinstance(msg, bytes) else self.ws[role].send_text(json.dumps(msg)))

    async def broadcast(self, msg):
        for r in self.ws:
            await self.send(r, msg)

    def turn_changed(self, index):
        self.changed_turns.append(index)

    async def set_role_score(self, score):
        await self.send("patient", {"type": "role_score", "score": score})

    async def tick_topic(self, topic_id, done, source=None):
        self.ticked.append((topic_id, done))
        self.store.set_topic_done(self.session_id, topic_id, done)
        await self.broadcast({"type": "topic", "id": topic_id, "isDone": done})
