from auth_helpers import AUTH_HEADERS
import pytest
from fastapi.testclient import TestClient

from app import overview, rest, scoring, store
from app.main import app
from test_core_store import env, feedback_for  # noqa: F401  (env is a fixture)


@pytest.fixture
def client(env):
    with TestClient(app, headers=AUTH_HEADERS) as c:
        yield c


def h(device):
    return {"X-Device-ID": device}


def test_health_and_next_case(client):
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/v1/cases/next").json()["id"] == "fake-case"


def test_patient_creates_doctor_joins(client):
    r = client.post("/v1/sessions", json={"role": "patient", "partner": "partner", "caseId": "fake-case"},
                    headers=h("pat"))
    assert r.status_code == 200
    body = r.json()
    assert len(body["code"]) == 6 and body["case"]["name"] == "Thomas"
    sid, code = body["sessionId"], body["code"]

    join = client.post("/v1/sessions/join", json={"code": code}, headers=h("doc"))
    assert join.status_code == 200 and join.json() == {"sessionId": sid, "case": body["case"]}
    assert client.post("/v1/sessions/join", json={"code": code}, headers=h("doc")).status_code == 200
    assert client.post("/v1/sessions/join", json={"code": code}, headers=h("doc2")).status_code == 409
    assert client.post("/v1/sessions/join", json={"code": code}, headers=h("pat")).status_code == 409
    assert store.get_session(sid).doctor_device == "doc"

    topics = client.get(f"/v1/sessions/{sid}/debrief-topics").json()
    assert [t["id"] for t in topics] == ["felt", "missed"] and not any(t["isDone"] for t in topics)

    store.set_phase(sid, "finished")
    assert client.post("/v1/sessions/join", json={"code": code}, headers=h("doc")).status_code == 404


def test_ai_session_without_case_id(client):
    r = client.post("/v1/sessions", json={"role": "doctor", "partner": "ai"}, headers=h("doc"))
    assert r.status_code == 200 and r.json()["code"] is None


def test_bad_input(client):
    r = client.post("/v1/sessions", json={"role": "doctor", "partner": "partner"}, headers=h("doc"))
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    r = client.post("/v1/sessions", json={"role": "nurse"}, headers=h("doc"))
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    r = client.post("/v1/sessions", json={"role": "patient"})
    assert r.status_code == 422 and "X-Device-ID" in r.json()["detail"]
    assert client.post("/v1/sessions", json={"role": "patient", "caseId": "nope"}, headers=h("a")).status_code == 404
    assert client.post("/v1/sessions/join", json={"code": "000000"}, headers=h("a")).status_code == 404
    assert client.get("/v1/sessions/nope/debrief-topics").status_code == 404


def test_feedback_states(client, monkeypatch):
    assert client.get("/v1/sessions/nope/feedback").status_code == 404
    demo = client.get("/v1/sessions/session-thomas-today/feedback").json()
    assert {k: v for k, v in demo.items() if k not in ("patientCase", "transcript")} == overview.DEMO_FEEDBACK
    assert demo["patientCase"]["id"] == "thomas-58-chest-tightness"
    assert len(demo["transcript"]) == 23
    assert demo["transcript"][0] == {"id": 1, "speaker": "doctor", "seconds": 2,
                                     "text": "Hello, I'm the doctor today. What brings you in?"}

    sid = client.post("/v1/sessions", json={"role": "doctor", "partner": "ai"}, headers=h("doc")).json()["sessionId"]
    r = client.get(f"/v1/sessions/{sid}/feedback")
    assert r.status_code == 202 and r.json() == {"status": "scoring"}

    started = []
    monkeypatch.setattr(scoring, "on_debrief_ended", started.append)
    store.set_phase(sid, "finished")
    assert client.get(f"/v1/sessions/{sid}/feedback").status_code == 202
    assert started == [sid]  # a finished session without feedback gets its scoring (re)started

    store.add_turn(sid, "live", 0, "doctor", "Where is the pain?", 1.7)
    store.add_turn(sid, "live", 1, None, "In the middle.", 4.2)
    store.save_feedback(sid, feedback_for(sid))  # stored without patientCase and transcript, like old rows
    r = client.get(f"/v1/sessions/{sid}/feedback")
    assert r.status_code == 200 and r.json()["sessionID"] == sid
    assert r.json()["patientCase"]["id"] == "fake-case"
    assert r.json()["transcript"] == [{"id": 0, "speaker": "doctor", "seconds": 1, "text": "Where is the pain?"},
                                      {"id": 1, "speaker": "patient", "seconds": 4, "text": "In the middle."}]
    assert "transcript" not in store.get_feedback(sid)


def test_transcript_fills_missing_roles_by_alternation():
    turns = [{"index": i, "role": r, "text": "x", "atSeconds": i} for i, r in
             enumerate([None, None, "doctor", None, "doctor", "doctor", None])]
    assert [t["speaker"] for t in rest.transcript(turns)] == [
        "doctor", "patient", "doctor", "patient", "doctor", "doctor", "patient"]
    assert rest.transcript([]) == []


def test_sessions_and_overview(client):
    rows = client.get("/v1/sessions", headers=h("doc")).json()
    assert [r["id"] for r in rows] == ["session-thomas-today", "session-emily-nov26", "session-claudia-nov24", "session-daniel-nov20",
                                     "session-ryan-nov17", "session-margaret-nov12"]
    o = client.get("/v1/overview", headers=h("doc")).json()
    assert o["maxScore"] == 30 and [p["kind"] for p in o["periods"]] == ["twoWeeks", "sixMonths"]
    assert client.get("/v1/overview").status_code == 422
