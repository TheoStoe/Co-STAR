"""Store tests, plus the fixtures the other core tests import (temp database, fake case)."""
import sys
import types
from dataclasses import dataclass, replace

import pytest

from app import store


@dataclass(frozen=True)
class FakeCase:
    id: str
    public: dict
    briefing: str
    checklist: list
    debrief_topics: list


FAKE_CASE = FakeCase(
    id="fake-case",
    public={"id": "fake-case", "name": "Thomas", "age": 58, "chiefComplaint": "Chest tightness"},
    briefing="Thomas, 58, chest tightness on stairs for 2 weeks. Smokes 20 a day but says a few times a week.",
    checklist=["Location", "Radiation", "Smoking", "Allergies"],
    debrief_topics=[{"id": "felt", "name": "How did it feel?", "category": "empathy"},
                    {"id": "missed", "name": "What was missed?", "category": "history"}],
)


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("COSTAR_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("COSTAR_DEMO_HISTORY", "1")
    fake = types.ModuleType("app.cases")
    fake.DEFAULT_CASE_ID = FAKE_CASE.id
    demo = replace(FAKE_CASE, id="thomas-58-chest-tightness", public={**FAKE_CASE.public, "id": "thomas-58-chest-tightness"})
    fake.get_case = lambda case_id: {FAKE_CASE.id: FAKE_CASE, demo.id: demo}[case_id]
    monkeypatch.setitem(sys.modules, "app.cases", fake)
    return FAKE_CASE


def feedback_for(session_id, statuses=("ok", "ok", "missed", "skipped"), comm=(4, 4, 4, 4)):
    names = FAKE_CASE.checklist
    return {
        "sessionID": session_id,
        "checklist": [{"name": n, "status": s, "finding": None, "studentAnswer": None, "tip": None}
                      for n, s in zip(names, statuses)],
        "communication": [{"category": c, "score": s, "good": "g", "bad": "b", "quote": None}
                          for c, s in zip(["empathy", "structure", "verbal", "nonVerbal"], comm)],
        "summary": "s", "strength": "s", "nextTime": "n", "changeSinceLast": 0, "sources": [],
    }


def finished_partner_session(patient="pat", doctor="doc", **kw):
    s = store.create_session(FAKE_CASE.id, "partner", patient, FAKE_CASE.debrief_topics)
    store.set_doctor_device(s.id, doctor)
    store.set_phase(s.id, "finished")
    store.save_feedback(s.id, feedback_for(s.id, **kw))
    return s


def test_partner_session_has_code_and_topics(env):
    s = store.create_session(env.id, "partner", "phone-a", env.debrief_topics)
    assert len(s.code) == 6 and s.code.isdigit()
    assert (s.mode, s.phase, s.patient_device, s.doctor_device) == ("partner", "waiting", "phone-a", None)
    assert store.find_open_session_by_code(s.code).id == s.id
    assert store.get_topics(s.id) == [
        {"id": "felt", "name": "How did it feel?", "category": "empathy", "isDone": False},
        {"id": "missed", "name": "What was missed?", "category": "history", "isDone": False},
    ]
    store.set_topic_done(s.id, "missed", True)
    assert store.get_topics(s.id)[1]["isDone"] is True


def test_ai_session_has_no_code(env):
    s = store.create_session(env.id, "ai", "phone-a", [])
    assert s.code is None and s.doctor_device == "phone-a" and s.patient_device is None


def test_codes_unique_among_open_sessions(env, monkeypatch):
    first = store.create_session(env.id, "partner", "a", [])
    picks = iter([int(first.code), int(first.code), 123456])
    monkeypatch.setattr(store.secrets, "randbelow", lambda n: next(picks))
    second = store.create_session(env.id, "partner", "b", [])
    assert second.code == "123456"


def test_finished_code_is_free_again(env):
    s = store.create_session(env.id, "partner", "a", [])
    store.set_phase(s.id, "finished")
    assert store.find_open_session_by_code(s.code) is None


def test_set_phase_stamps_times_once(env):
    s = store.create_session(env.id, "ai", "a", [])
    store.set_phase(s.id, "live")
    first = store.get_session(s.id).live_started_at
    store.set_phase(s.id, "live")
    store.set_phase(s.id, "debrief")
    store.set_phase(s.id, "finished")
    row = store.get_session(s.id)
    assert row.phase == "finished" and row.live_started_at == first
    assert row.live_ended_at and row.finished_at


def test_turns_and_cues(env):
    s = store.create_session(env.id, "partner", "a", [])
    store.add_turn(s.id, "live", 0, None, "Where is the pain?", 1.5)
    store.add_turn(s.id, "live", 1, "patient", "Middle of the chest.", 4.0)
    store.add_turn(s.id, "debrief", 0, "doctor", "I forgot radiation.", 2.0)
    store.set_turn_role(s.id, "live", 0, "doctor")
    assert store.get_turns(s.id, "live") == [
        {"index": 0, "role": "doctor", "text": "Where is the pain?", "atSeconds": 1.5},
        {"index": 1, "role": "patient", "text": "Middle of the chest.", "atSeconds": 4.0},
    ]
    assert len(store.get_turns(s.id, "debrief")) == 1
    store.add_cue(s.id, 1, "Smoking", "A few times a week", True)
    assert store.get_cues(s.id) == [{"turnIndex": 1, "topic": "Smoking", "keyword": "A few times a week",
                                     "spoken": True}]


def test_finished_session_belongs_to_both_devices(env):
    s = finished_partner_session()
    assert store.get_feedback(s.id)["sessionID"] == s.id
    [as_patient] = store.finished_sessions("pat")
    [as_doctor] = store.finished_sessions("doc")
    assert as_patient["role"] == "patient" and as_doctor["role"] == "doctor"
    assert store.finished_sessions("someone-else") == []


def test_simultaneous_first_requests_initialize_database_once(env, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    workers = 12
    connected = Barrier(workers)
    connect = store.sqlite3.connect
    initializations = []

    def simultaneous_connect(*args, **kwargs):
        connection = connect(*args, **kwargs)
        connection.set_trace_callback(
            lambda sql: initializations.append(sql) if sql == "PRAGMA journal_mode=WAL" else None)
        connected.wait(timeout=10)
        return connection

    monkeypatch.setattr(store.sqlite3, "connect", simultaneous_connect)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda _: store.finished_sessions("phone-a"), range(workers)))
    assert results == [[] for _ in range(workers)]
    assert len(initializations) == 1
