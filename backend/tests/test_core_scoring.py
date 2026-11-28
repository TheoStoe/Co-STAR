"""Scoring with Claude mocked: _ask_json is replaced by a fake that answers per model."""
import asyncio

from app import config, overview, scoring, store
from test_core_store import env  # noqa: F401  (env is a fixture)

PASS1 = {
    "checklist": [  # Allergies left out on purpose: a missing item counts as missed
        {"name": "Smoking", "status": "missed", "finding": "\"A few times a week\"", "tip": "He downplays. Ask pack-years."},
        {"name": "Location", "status": "ok", "finding": "Middle of the chest", "tip": ""},
        {"name": "Radiation", "status": "missed", "finding": "", "tip": "Arm or jaw pain points to angina."},
    ],
    "communication": {c: {"score": 4, "good": "Calm pace", "bad": "No summary", "quote": ""}
                      for c in ["empathy", "structure", "verbal", "nonVerbal"]},
    "summary": "Good start. Ask more.", "strength": "Open questions first", "nextTime": "Ask how much he smokes",
}
PASS2 = {"items": [
    {"name": "Radiation", "studentAnswer": "Forgot.", "status": "missed", "tip": ""},
    {"name": "Smoking", "studentAnswer": "", "status": "skipped", "tip": ""},  # no reason given: must stay missed
    {"name": "Allergies", "studentAnswer": "No drugs planned yet.", "status": "skipped",
     "tip": "Fair. Ask before prescribing."},
]}

LIVE = [
    ("doctor", "Hello, I'm the doctor today. What brings you in?"),
    ("patient", "Just a bit tired lately, and there is this tightness in my chest on the stairs."),
    ("doctor", "Where exactly do you feel it?"),
    ("patient", "Here, in the middle of my chest."),
    ("doctor", "Do you smoke at all?"),
    ("patient", "A few times a week, not much really."),
]


def fake_claude(monkeypatch, fail_times=0, delay=0.0):
    calls = []

    async def fake(model, system, user, schema, effort, timeout):
        calls.append(model)
        await asyncio.sleep(delay if model == config.SCORING_MODEL else 0)
        if len([m for m in calls if m == model]) <= fail_times:
            raise RuntimeError("boom")
        return PASS1 if model == config.SCORING_MODEL else PASS2

    monkeypatch.setattr(scoring, "_ask_json", fake)
    return calls


def new_session(case, live=LIVE, debrief=()):
    s = store.create_session(case.id, "ai", "doc", case.debrief_topics)
    for i, (role, text) in enumerate(live):
        store.add_turn(s.id, "live", i, role, text, i * 4.0)
    for i, (role, text) in enumerate(debrief):
        store.add_turn(s.id, "debrief", i, role, text, i * 3.0)
    return s.id


def run_both(sid, between=None):
    async def main():
        store.set_phase(sid, "debrief")
        scoring.on_live_ended(sid)  # returns at once
        if between:
            between()
        store.set_phase(sid, "finished")
        scoring.on_debrief_ended(sid)
        while store.get_feedback(sid) is None:
            await asyncio.sleep(0.01)
    asyncio.run(main())
    return store.get_feedback(sid)


def test_two_passes(env, monkeypatch):
    calls = fake_claude(monkeypatch, delay=0.05)  # pass 2 must wait for the slower pass 1
    sid = new_session(env, debrief=[("doctor", "I forgot radiation."), ("doctor", "No drugs planned, so no allergies.")])
    fb = run_both(sid)
    assert calls == [config.SCORING_MODEL, config.DEBRIEF_SCORING_MODEL]
    by_name = {c["name"]: c for c in fb["checklist"]}
    assert [c["name"] for c in fb["checklist"]] == env.checklist
    assert by_name["Location"] == {"name": "Location", "status": "ok", "finding": "“Middle of the chest”",
                                   "studentAnswer": None, "tip": None}
    assert by_name["Smoking"]["finding"] == "“A few times a week”"
    assert by_name["Smoking"]["status"] == "missed" and by_name["Smoking"]["studentAnswer"] is None
    assert by_name["Allergies"] == {"name": "Allergies", "status": "skipped", "finding": None,
                                    "studentAnswer": "“No drugs planned yet.”", "tip": "Fair. Ask before prescribing."}
    assert by_name["Radiation"]["status"] == "missed"
    assert by_name["Radiation"]["studentAnswer"] == "“Forgot.”"
    assert by_name["Radiation"]["tip"] == "Arm or jaw pain points to angina."  # empty tip keeps the old one
    assert fb["sources"] == scoring.SOURCES
    assert [c["category"] for c in fb["communication"]] == ["empathy", "structure", "verbal", "nonVerbal"]
    assert fb["communication"][0]["quote"] is None
    assert fb["changeSinceLast"] == overview.total(fb) - 21  # previous = demo Thomas session


def test_change_since_last_is_zero_without_history(env, monkeypatch):
    monkeypatch.setenv("COSTAR_DEMO_HISTORY", "0")
    fake_claude(monkeypatch)
    assert run_both(new_session(env))["changeSinceLast"] == 0


def test_empty_debrief_skips_pass_2(env, monkeypatch):
    calls = fake_claude(monkeypatch)
    fb = run_both(new_session(env))
    assert calls == [config.SCORING_MODEL]
    assert all(c["studentAnswer"] is None for c in fb["checklist"])


def test_short_transcript_needs_no_claude(env, monkeypatch):
    calls = fake_claude(monkeypatch)
    for live in ([], [("doctor", "Hello.")]):
        fb = run_both(new_session(env, live=live, debrief=[("doctor", "We had no time.")]))
        assert calls == []
        assert all(c["status"] == "missed" for c in fb["checklist"])
        assert "too little conversation" in fb["summary"]
        assert all(r["score"] == 1 for r in fb["communication"])


def test_retry_once_then_succeed(env, monkeypatch):
    calls = fake_claude(monkeypatch, fail_times=1)
    fb = run_both(new_session(env))
    assert calls == [config.SCORING_MODEL, config.SCORING_MODEL]
    assert fb["summary"] == "Good start. Ask more."


def test_two_failures_store_fallback(env, monkeypatch):
    calls = fake_claude(monkeypatch, fail_times=5)
    fb = run_both(new_session(env, debrief=[("doctor", "I forgot radiation.")]))
    assert calls.count(config.SCORING_MODEL) == 2
    assert "scoring failed" in fb["summary"] and len(fb["checklist"]) == len(env.checklist)
    assert config.DEBRIEF_SCORING_MODEL not in calls  # placeholders get no pass 2


def test_debrief_end_without_live_end(env, monkeypatch):
    fake_claude(monkeypatch)
    sid = new_session(env)

    async def main():
        store.set_phase(sid, "finished")
        scoring.on_debrief_ended(sid)
        scoring.on_debrief_ended(sid)  # a second call is a no-op
        while store.get_feedback(sid) is None:
            await asyncio.sleep(0.01)
    asyncio.run(main())
    assert store.get_feedback(sid)["summary"] == "Good start. Ask more."


def test_transcript_and_timing_text():
    turns = [{"index": 0, "role": "doctor", "text": "Where is it?", "atSeconds": 2},
             {"index": 1, "role": None, "text": "Here.", "atSeconds": 65}]
    assert scoring.transcript_text(turns) == "[0:02] Doctor: Where is it?\n[1:05] Unknown: Here."
    assert scoring.timing_text(turns).startswith("1:05 long; doctor 1 turns")
    assert scoring.quoted('"Forgot."') == "“Forgot.”" and scoring.quoted("  ") is None
