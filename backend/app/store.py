"""SQLite storage, the only module that touches the database. All functions are sync and fast (WAL mode)."""
import json
import secrets
import sqlite3
from threading import Lock
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    code TEXT,
    case_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    phase TEXT NOT NULL,
    patient_device TEXT,
    doctor_device TEXT,
    created_at TEXT NOT NULL,
    live_started_at TEXT,
    live_ended_at TEXT,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS sessions_code ON sessions(code);
CREATE TABLE IF NOT EXISTS turns (
    session_id TEXT NOT NULL,
    phase TEXT NOT NULL,
    idx INTEGER NOT NULL,
    role TEXT,
    text TEXT NOT NULL,
    at_seconds REAL NOT NULL,
    PRIMARY KEY (session_id, phase, idx)
);
CREATE TABLE IF NOT EXISTS cues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    turn_index INTEGER,
    topic TEXT NOT NULL,
    keyword TEXT NOT NULL,
    spoken INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS topics (
    session_id TEXT NOT NULL,
    id TEXT NOT NULL,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    is_done INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (session_id, id)
);
CREATE TABLE IF NOT EXISTS feedback (
    session_id TEXT PRIMARY KEY,
    json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

_ready: set[str] = set()  # database files whose schema exists in this process
_schema_lock = Lock()


@dataclass
class SessionRow:
    id: str
    code: str | None
    case_id: str
    mode: str  # "partner" | "ai"
    phase: str  # "waiting" | "live" | "debrief" | "finished"
    patient_device: str | None
    doctor_device: str | None
    created_at: str
    live_started_at: str | None
    live_ended_at: str | None
    finished_at: str | None


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _db() -> sqlite3.Connection:
    path = config.db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        # Overview and sessions arrive together on first launch. Only one connection may
        # switch journal mode and create the schema; other requests wait until it is ready.
        with _schema_lock:
            if str(path) not in _ready:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.executescript(SCHEMA)
                _ready.add(str(path))
    except Exception:
        conn.close()
        raise
    return conn


def _write(sql: str, args: tuple = ()) -> None:
    with closing(_db()) as conn, conn:
        conn.execute(sql, args)


def _rows(sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    with closing(_db()) as conn:
        return conn.execute(sql, args).fetchall()


# Sessions

def _new_code(conn: sqlite3.Connection) -> str:
    while True:
        code = f"{secrets.randbelow(1_000_000):06d}"
        if not conn.execute("SELECT 1 FROM sessions WHERE code = ? AND phase != 'finished'", (code,)).fetchone():
            return code


def create_session(case_id: str, mode: str, device: str, topics: list[dict]) -> SessionRow:
    """mode "partner": the device is the patient and gets a code. mode "ai": the device is the doctor, no code."""
    session_id = secrets.token_hex(8)
    with closing(_db()) as conn, conn:
        code = _new_code(conn) if mode == "partner" else None
        patient, doctor = (device, None) if mode == "partner" else (None, device)
        conn.execute(
            "INSERT INTO sessions (id, code, case_id, mode, phase, patient_device, doctor_device, created_at) "
            "VALUES (?, ?, ?, ?, 'waiting', ?, ?, ?)",
            (session_id, code, case_id, mode, patient, doctor, now_iso()))
        conn.executemany(
            "INSERT INTO topics (session_id, id, position, name, category) VALUES (?, ?, ?, ?, ?)",
            [(session_id, t["id"], i, t["name"], t["category"]) for i, t in enumerate(topics)])
    return get_session(session_id)


def get_session(session_id) -> SessionRow | None:
    rows = _rows("SELECT * FROM sessions WHERE id = ?", (session_id,))
    return SessionRow(**dict(rows[0])) if rows else None


def find_open_session_by_code(code: str) -> SessionRow | None:
    rows = _rows("SELECT * FROM sessions WHERE code = ? AND phase != 'finished' ORDER BY created_at DESC", (code,))
    return SessionRow(**dict(rows[0])) if rows else None


def set_doctor_device(session_id, device: str) -> None:
    _write("UPDATE sessions SET doctor_device = ? WHERE id = ?", (device, session_id))


def set_phase(session_id, phase) -> None:
    """Also stamps the time of the first entry into live, debrief (= live ended) and finished."""
    column = {"live": "live_started_at", "debrief": "live_ended_at", "finished": "finished_at"}.get(phase)
    if column:
        _write(f"UPDATE sessions SET phase = ?, {column} = COALESCE({column}, ?) WHERE id = ?",
               (phase, now_iso(), session_id))
    else:
        _write("UPDATE sessions SET phase = ? WHERE id = ?", (phase, session_id))


# Turns and cues

def add_turn(session_id, phase, index, role, text, at_seconds) -> None:
    # REPLACE: a reconnecting phone may send the same turn index again.
    _write("INSERT OR REPLACE INTO turns (session_id, phase, idx, role, text, at_seconds) VALUES (?, ?, ?, ?, ?, ?)",
           (session_id, phase, index, role, text, at_seconds))


def set_turn_role(session_id, phase, index, role) -> None:
    _write("UPDATE turns SET role = ? WHERE session_id = ? AND phase = ? AND idx = ?", (role, session_id, phase, index))


def get_turns(session_id, phase) -> list[dict]:
    rows = _rows("SELECT idx, role, text, at_seconds FROM turns WHERE session_id = ? AND phase = ? ORDER BY idx",
                 (session_id, phase))
    return [{"index": r["idx"], "role": r["role"], "text": r["text"], "atSeconds": r["at_seconds"]} for r in rows]


def add_cue(session_id, turn_index, topic, keyword, spoken) -> None:
    _write("INSERT INTO cues (session_id, turn_index, topic, keyword, spoken, created_at) VALUES (?, ?, ?, ?, ?, ?)",
           (session_id, turn_index, topic, keyword, int(bool(spoken)), now_iso()))


def get_cues(session_id) -> list[dict]:
    rows = _rows("SELECT turn_index, topic, keyword, spoken FROM cues WHERE session_id = ? ORDER BY id", (session_id,))
    return [{"turnIndex": r["turn_index"], "topic": r["topic"], "keyword": r["keyword"], "spoken": bool(r["spoken"])}
            for r in rows]


# Debrief topics

def get_topics(session_id) -> list[dict]:
    rows = _rows("SELECT id, name, category, is_done FROM topics WHERE session_id = ? ORDER BY position", (session_id,))
    return [{"id": r["id"], "name": r["name"], "category": r["category"], "isDone": bool(r["is_done"])} for r in rows]


def set_topic_done(session_id, topic_id, done) -> None:
    _write("UPDATE topics SET is_done = ? WHERE session_id = ? AND id = ?", (int(bool(done)), session_id, topic_id))


# Feedback

def save_feedback(session_id, feedback: dict) -> None:
    _write("INSERT OR REPLACE INTO feedback (session_id, json, created_at) VALUES (?, ?, ?)",
           (session_id, json.dumps(feedback, ensure_ascii=False), now_iso()))


def get_feedback(session_id) -> dict | None:
    rows = _rows("SELECT json FROM feedback WHERE session_id = ?", (session_id,))
    return json.loads(rows[0]["json"]) if rows else None


def finished_sessions(device: str) -> list[dict]:
    """Finished sessions of this device that have feedback, newest first: {session: SessionRow, role, feedback}."""
    rows = _rows(
        "SELECT s.*, f.json AS feedback_json FROM sessions s JOIN feedback f ON f.session_id = s.id "
        "WHERE s.phase = 'finished' AND (s.patient_device = ? OR s.doctor_device = ?) ORDER BY s.finished_at DESC",
        (device, device))
    out = []
    for r in rows:
        data = dict(r)
        feedback = json.loads(data.pop("feedback_json"))
        session = SessionRow(**data)
        out.append({"session": session, "role": "doctor" if session.doctor_device == device else "patient",
                    "feedback": feedback})
    return out
