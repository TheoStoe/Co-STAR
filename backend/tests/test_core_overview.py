from datetime import date

from app import overview
from test_core_store import env, finished_partner_session  # noqa: F401  (env is a fixture)

DESIGN_TODAY = date(2026, 11, 28)


def test_history_score_matches_swift():
    item = lambda s: {"status": s}  # noqa: E731
    assert overview.history_score([item("ok"), item("missed"), item("missed"), item("missed")]) == 3  # 2.5 -> 3
    assert overview.history_score([item("skipped")]) == 0
    assert overview.history_score([]) == 0
    assert overview.total(overview.DEMO_FEEDBACK) == 21


def test_demo_overview_equals_sample_data(env):
    o = overview.overview("new-phone", today=DESIGN_TODAY)
    assert (o["lastScore"], o["maxScore"], o["streakDays"]) == (21, 30, 6)
    assert o["periods"] == overview.DEMO_PERIODS
    two_weeks = {d["category"]: (d["from"], d["to"]) for d in o["periods"][0]["deltas"]}
    assert two_weeks == {"history": (6, 7), "empathy": (1, 3), "structure": (3, 4), "verbal": (3, 4),
                         "nonVerbal": (3, 3)}
    assert o["dailyPractice"][0] == {"date": "2026-06-08", "sessions": 0}
    assert o["dailyPractice"][-1] == {"date": "2026-11-28", "sessions": 3}
    assert [d["sessions"] for d in o["dailyPractice"]] == overview.DEMO_DAILY_COUNTS


def test_demo_session_list_equals_sample_data(env):
    rows = overview.session_summaries("new-phone", today=DESIGN_TODAY)
    assert [(r["id"], r["points"], r["dateLabel"], r["subtitle"], r["isSubtitleHighlighted"]) for r in rows] == [
        ("session-thomas-today", 21, "Today", "Chest tightness", False),
        ("session-emily-nov26", 20, "Thu", "Flank pain", False),
        ("session-claudia-nov24", 19, "Partner · Tue", "Partner missed: past clots", True),
        ("session-daniel-nov20", 18, "Nov 20", "Abdominal pain", False),
        ("session-ryan-nov17", 17, "Nov 17", "Burning chest pain", False),
        ("session-margaret-nov12", 15, "Nov 12", "Sudden headache", False),
    ]


def test_demo_off_gives_empty_overview(env, monkeypatch):
    monkeypatch.setenv("COSTAR_DEMO_HISTORY", "0")
    o = overview.overview("new-phone", today=DESIGN_TODAY)
    assert o["lastScore"] == 0 and o["streakDays"] == 0
    assert sum(d["sessions"] for d in o["dailyPractice"]) == 0
    assert all(d["from"] == d["to"] == 0 for p in o["periods"] for d in p["deltas"])
    assert overview.session_summaries("new-phone") == []
    assert overview.demo_feedback("session-thomas-today") is None


def test_real_sessions_come_first_and_set_last_score(env):
    s = finished_partner_session(patient="pat", doctor="doc")  # history 7 (2 of 3), communication 16
    rows = overview.session_summaries("doc")
    assert rows[0] == {"id": s.id, "patientName": "Thomas", "patientAge": 58,
                       "portraitPath": None, "role": "doctor",
                       "subtitle": "Chest tightness", "isSubtitleHighlighted": False, "points": 23,
                       "dateLabel": "Today"}
    assert len(rows) == 7
    patient_row = overview.session_summaries("pat")[0]
    assert patient_row["dateLabel"] == "Partner · Today"
    assert (patient_row["subtitle"], patient_row["isSubtitleHighlighted"]) == ("Partner missed: smoking", True)

    o = overview.overview("doc")
    assert o["lastScore"] == 23
    assert o["dailyPractice"][-1] == {"date": date.today().isoformat(), "sessions": o["dailyPractice"][-1]["sessions"]}
    assert o["dailyPractice"][-1]["sessions"] >= 1 and o["streakDays"] >= 1
    for period in o["periods"]:  # computed rule now: "to" is the latest session
        to = {d["category"]: d["to"] for d in period["deltas"]}
        assert to == {"history": 7, "empathy": 4, "structure": 4, "verbal": 4, "nonVerbal": 4}


def test_period_rule_averages_first_third(env, monkeypatch):
    monkeypatch.setenv("COSTAR_DEMO_HISTORY", "0")
    mk = lambda d, h: {"date": d, "scores": {"history": h, "empathy": 1, "structure": 1, "verbal": 1,  # noqa: E731
                                             "nonVerbal": 1}}
    items = [mk(date(2026, 11, 28), 9), mk(date(2026, 11, 20), 2), mk(date(2026, 11, 16), 4), mk(date(2026, 11, 15), 5)]
    p = overview._period("twoWeeks", items, date(2026, 11, 28))  # first third: Nov 15 to Nov 18
    assert p["deltas"][0] == {"category": "history", "from": 5, "to": 9, "max": 10}  # avg(4, 5) = 4.5 -> 5


def test_date_labels():
    assert overview.date_label(date(2026, 11, 28), "doctor", DESIGN_TODAY) == "Today"
    assert overview.date_label(date(2026, 11, 22), "doctor", DESIGN_TODAY) == "Sun"
    assert overview.date_label(date(2026, 11, 21), "patient", DESIGN_TODAY) == "Partner · Nov 21"
