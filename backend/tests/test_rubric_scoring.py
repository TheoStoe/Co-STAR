"""The rubric scorer with Claude mocked: case preparation, the points, and the mapping to today's feedback shape."""
import asyncio
from dataclasses import make_dataclass

from app import config, overview, rubric_scoring, scoring
from app.cases import CASES
from eval.evaluation_sensitivity_test import suite
from test_core_scoring import LIVE, new_session, run_both
from test_core_store import FAKE_CASE, env  # noqa: F401  (env is a fixture)

THOMAS = CASES["thomas-58-chest-tightness"]
MISSED = {"H04", "H10:sweating or nausea", "H16:smoking", "E03", "E04", "S03"}


def answer(case, missed=MISSED, non_verbal=4, leave_out=()):
    """What Claude returns: every applicable item met, except the ones in `missed`."""
    ids = [i["id"] for i in rubric_scoring.prepare(case)["items"] if i["applies"] != "no" and i["id"] not in leave_out]
    return {
        "items": [{"id": i, "met": i not in missed, "finding": "On the stairs", "tip": "Ask about it."} for i in ids],
        "communication": {c: {"good": "Calm pace", "bad": "No summary", "quote": ""} for c in scoring.COMMUNICATION},
        "nonVerbalScore": non_verbal, "summary": "Good start. Ask more.", "strength": "Open questions first",
        "nextTime": "Ask about red flags",
    }


def fake_claude(monkeypatch, case, **kw):
    seen = {}

    async def fake(model, system, user, schema, effort, timeout):
        seen.update(user=user, schema=schema)
        return answer(case, **kw)

    monkeypatch.setattr(scoring, "_ask_json", fake)
    return seen


def test_every_app_case_is_prepared_and_matches_the_sensitivity_test():
    bench = {c.id: suite.payload(c)["items"] for c in suite.load_cases()}
    for case in CASES.values():
        items = rubric_scoring.prepare(case)["items"]
        names = rubric_scoring.checklist_names(case)
        assert len(names) == len(set(names)), case.id  # the debrief pass finds items by name
        if case.id in bench:
            assert items == bench[case.id]
    assert set(bench) <= set(CASES)
    assert rubric_scoring.checklist_names(THOMAS)[:3] == ["When it started", "Course since onset", "Location"]
    assert "Red flag: pain at rest" in rubric_scoring.checklist_names(THOMAS)
    assert "Gynaecological history" not in rubric_scoring.checklist_names(THOMAS)  # H19 does not apply


def test_score_gives_one_value_per_item(monkeypatch):
    seen = fake_claude(monkeypatch, THOMAS, leave_out={"H05"})
    points = asyncio.run(rubric_scoring.score(rubric_scoring.prepare(THOMAS), []))
    assert points["H19"] is None and "H19" not in seen["schema"]["properties"]["items"]["items"]["properties"]["id"]["enum"]
    assert points["H05"] == 0  # an item Claude left out counts as missed
    assert points["H04"] == 0 and points["H01"] == 1 and points["H10:pain at rest"] == 1
    assert "H10:pain at rest | [Red flag]: pain at rest | Insert one red flag" in seen["user"]


def test_feedback_keeps_todays_shape(monkeypatch):
    fake_claude(monkeypatch, THOMAS)
    draft = asyncio.run(rubric_scoring.score_roleplay(THOMAS, []))
    by_name = {c["name"]: c for c in draft["checklist"]}
    assert list(by_name) == rubric_scoring.checklist_names(THOMAS)
    assert by_name["Radiation"] == {"name": "Radiation", "status": "missed", "finding": "“On the stairs”",
                                    "studentAnswer": None, "tip": "Ask about it."}
    assert by_name["Location"]["status"] == "ok" and by_name["Location"]["tip"] is None
    assert by_name["Red flag: sweating or nausea"]["status"] == "missed" and by_name["Smoking"]["status"] == "missed"
    scores = {c["category"]: c["score"] for c in draft["communication"]}
    assert scores == {"empathy": 3, "structure": 4, "verbal": 5, "nonVerbal": 4}  # 3 of 5, 3 of 4, 3 of 3, Claude
    assert len(draft["checklist"]) == 22 and overview.scores(draft)["history"] == 9  # 19 of 22 history items
    assert draft["rubric"]["H19"] is None and draft["rubric"]["E03"] == 0


def test_ratings_from_points(monkeypatch):
    items = rubric_scoring.prepare(THOMAS)["items"]
    empathy = [i["id"] for i in items if i["category"] == "Empathy"]
    for met, expected in [(0, 1), (1, 2), (2, 3), (3, 3), (4, 4), (5, 5)]:
        points = {i["id"]: 0 for i in items} | {i: 1 for i in empathy[:met]}
        assert rubric_scoring.rating(points, items, "Empathy") == expected
    fake_claude(monkeypatch, THOMAS, missed={"N01"}, non_verbal=5)
    draft = asyncio.run(rubric_scoring.score_roleplay(THOMAS, []))
    assert draft["communication"][3]["score"] == 3  # an interruption caps the non-verbal rating


def test_the_app_uses_the_rubric_scorer_when_switched_on(env, monkeypatch):
    case = make_dataclass("C", ["id", "public", "briefing", "checklist", "debrief_topics", "rubric"])(
        FAKE_CASE.id, FAKE_CASE.public, FAKE_CASE.briefing, FAKE_CASE.checklist, FAKE_CASE.debrief_topics,
        THOMAS.rubric)
    import sys
    monkeypatch.setattr(sys.modules["app.cases"], "get_case", lambda case_id: case)
    monkeypatch.setattr(config, "SCORING", "rubric")
    calls = []

    async def fake(model, system, user, schema, effort, timeout):
        calls.append(model)
        if model == config.SCORING_MODEL:
            return answer(THOMAS)
        names = schema["properties"]["items"]["items"]["properties"]["name"]["enum"]
        assert "Radiation" in names and not any(n.startswith("Red flag") for n in names)
        return {"items": [{"name": "Radiation", "studentAnswer": "Not needed yet.", "status": "skipped",
                           "tip": "Fine. Ask if time allows."}]}

    monkeypatch.setattr(scoring, "_ask_json", fake)
    fb = run_both(new_session(case, debrief=[("doctor", "Radiation was not needed yet.")]))
    assert calls == [config.SCORING_MODEL, config.DEBRIEF_SCORING_MODEL]
    by_name = {c["name"]: c for c in fb["checklist"]}
    assert by_name["Radiation"]["status"] == "skipped"
    assert by_name["Red flag: sweating or nausea"]["status"] == "missed"
    assert fb["sources"] == rubric_scoring.SOURCES and fb["rubric"]["H04"] == 0
    assert overview.total(fb) <= overview.MAX_SCORE

    short = run_both(new_session(case, live=LIVE[:1]))  # too short: placeholders with the rubric names
    assert [c["name"] for c in short["checklist"]] == rubric_scoring.checklist_names(case)


def test_the_legacy_scorer_runs_unless_switched(monkeypatch):
    assert scoring._scorer() is scoring.score_roleplay
    monkeypatch.setattr(config, "SCORING", "rubric")
    assert scoring._scorer() is rubric_scoring.score_roleplay
