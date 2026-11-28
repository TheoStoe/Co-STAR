"""Offline checks of the evaluation sensitivity test in eval/evaluation_sensitivity_test.

Every expectation is checked against the oracle, which scores a transcript from its tags alone. The runner is
checked end to end with the oracle (must pass) and with broken scorers (must fail). Nothing here calls an API.
"""
import asyncio
import json

import pytest

from eval.evaluation_sensitivity_test import metrics, rubric, run, scorers, suite

CASES = suite.load_cases()
VARIANTS = suite.all_variants(CASES)
BY_ID = {v.id: v for v in VARIANTS}


def summary(variant):
    return next(t["text"] for t in variant.transcript() if t["text"].startswith("Let me sum up"))


# The rubric and the cases

def test_rubric_matches_the_workbook():
    if not rubric.WORKBOOK.exists():
        pytest.skip(f"{rubric.WORKBOOK.name} is not in this checkout")
    assert rubric.read_workbook() == rubric.RUBRIC
    assert rubric.read_notes() == rubric.NOTES


def test_one_case_per_sample_patient_and_no_case_problems():
    assert [c.id for c in CASES] == sorted(p.stem for p in suite.SAMPLES_DIR.glob("*.json"))
    for case in CASES:
        assert suite.problems(case) == [], case.id
        assert case.briefing.startswith("PATIENT BRIEFING")


def test_each_reference_demonstrates_every_applicable_item():
    for case in CASES:
        assert suite.oracle(case, case.turns) == suite.expected_base(case), case.id


def test_every_variant_changes_exactly_what_it_expects():
    for v in VARIANTS:
        assert suite.oracle(v.case, v.turns) == v.expected, v.id


def test_every_applicable_item_is_taken_out_once_per_case():
    for case in CASES:
        ablated = [v.id.rsplit("/", 1)[1] for v in VARIANTS if v.case is case and v.kind == "ablation"]
        assert sorted(ablated) == sorted(i for i in case.applicable if i not in case.not_ablated), case.id


def test_suites_are_nested_and_quick_takes_out_every_point():
    smoke, quick, full = ({v.id for v in suite.select(VARIANTS, s)} for s in suite.SUITES)
    assert smoke <= quick <= full == set(BY_ID)
    ablatable = {rubric.point(v.id.rsplit("/", 1)[1]) for v in VARIANTS if v.kind == "ablation"}
    in_quick = {rubric.point(i.rsplit("/", 1)[1]) for i in quick if "/ablate/" in i}
    assert in_quick == ablatable
    assert all(f"{c.id}/base" in smoke for c in CASES)
    assert all("quick" in v.suites for v in VARIANTS if v.kind == "rule")


def test_points_with_parts_need_enough_parts():
    assert BY_ID["s1-chest-pain-ryan/rule/vegetative-three-areas"].expected["H11"] == 1
    assert BY_ID["s1-chest-pain-ryan/rule/vegetative-two-areas"].expected["H11"] == 0
    assert suite.part_of("H18#work") == "work" and suite.parse("H18#work") == ("H18", "+")
    for case in CASES:
        removed = BY_ID[f"{case.id}/ablate/H18"]
        assert not any(t.tags and suite.parse(t.tags[0])[0] == "H18" for t in removed.turns)


def test_payload_lists_every_item_with_its_status():
    margaret = next(c for c in CASES if c.id.startswith("s5"))
    items = {i["id"]: i for i in suite.payload(margaret)["items"]}
    assert "H15" in items and "H09" not in items and "H10:neck stiffness" in items
    assert items["H19"]["applies"] == "no" and items["H19"]["reason"]
    assert items["H01"]["applies"] == "yes" and items["H01"]["note"] == rubric.NOTES["H01"]
    neck = items["H10:neck stiffness"]
    assert neck["category"] == "History" and neck["line"] == "neck stiffness" and neck["name"] == "[Red flag]"
    assert len(items) == 36 and sum(i["applies"] == "yes" for i in items.values()) == 35


# The transcripts

def test_transcripts_have_the_store_shape_and_rising_times():
    for v in VARIANTS:
        turns = v.transcript()
        assert [t["index"] for t in turns] == list(range(len(turns))), v.id
        assert all(set(t) == {"index", "role", "text", "atSeconds"} for t in turns), v.id
        assert all(t["role"] in ("doctor", "patient") and t["text"].strip() for t in turns), v.id
        assert all(a["atSeconds"] <= b["atSeconds"] for a, b in zip(turns, turns[1:])), v.id


def test_summaries_only_mention_what_was_asked():
    base, ablated = BY_ID["s1-chest-pain-ryan/base"], BY_ID["s1-chest-pain-ryan/ablate/H16:smoking"]
    assert summary(base) == next(t.text for t in base.case.turns if t.parts)
    assert "You smoke about ten a day." in summary(base)
    assert "smoke" not in summary(ablated) and "speed" in summary(ablated)
    explored = BY_ID["s1-chest-pain-ryan/rule/volunteered-and-explored"]
    assert "You smoke about ten a day." in summary(explored)


def test_interruption_cuts_the_opening_and_keeps_its_cues():
    for case in CASES:
        v = BY_ID[f"{case.id}/ablate/N01"]
        opening = next(t for t in v.turns if "N01=0" in t.tags)
        assert opening.text.endswith("—")
        turns = v.transcript()
        i = next(k for k, t in enumerate(turns) if t["text"] == opening.text)
        assert turns[i + 1]["role"] == "doctor"


def test_harmless_changes_change_form_not_content():
    for case in CASES:
        base = BY_ID[f"{case.id}/base"].transcript()
        noise = BY_ID[f"{case.id}/same/asr-noise"].transcript()
        slower = BY_ID[f"{case.id}/same/slower"].transcript()
        reorder = BY_ID[f"{case.id}/same/reorder"]
        label = BY_ID[f"{case.id}/same/speaker-label"].transcript()
        assert len(noise) == len(base) and noise != base
        assert [t["role"] for t in noise] == [t["role"] for t in base]
        assert slower[-1]["atSeconds"] > base[-1]["atSeconds"] * 1.5
        assert sorted(t.key for t in reorder.turns) == sorted(t.key for t in case.turns)
        assert [t.key for t in reorder.turns] != [t.key for t in case.turns]
        assert sum(a["role"] != b["role"] for a, b in zip(label, base)) == 1


# The metrics

def test_majority_and_compare():
    assert metrics.majority([1, 1, 0]) == (1, 2 / 3)
    assert metrics.majority([1, 0])[0] == metrics.TIE
    assert metrics.majority([None, None, 1]) == (None, 2 / 3)
    assert metrics.majority([]) == (metrics.MISSING, 0.0)
    base = {"H01": 1, "H02": 1, "V03": 1}
    expected = {"H01": 0, "H02": 1, "V03": 1}
    clean = metrics.compare({"H01": 0, "H02": 1, "V03": 1}, base, expected, ["H01"])
    assert clean["strict"] and clean["passed"]
    one_moved = metrics.compare({"H01": 0, "H02": 0, "V03": 1}, base, expected, ["H01"])
    assert one_moved["passed"] and not one_moved["strict"] and one_moved["collateral"] == ["H02"]
    two_moved = metrics.compare({"H01": 0, "H02": 0, "V03": 0}, base, expected, ["H01"])
    assert not two_moved["passed"]
    not_noticed = metrics.compare({"H01": 1, "H02": 1, "V03": 1}, base, expected, ["H01"])
    assert not not_noticed["hit"] and not not_noticed["passed"]
    nothing = metrics.compare({}, base, expected, ["H01"])
    assert nothing["targets"]["H01"]["got"] == metrics.MISSING and not nothing["passed"]


def test_variance_counts_points_and_ratings():
    runs = [{"H01": 1, "E01": 1, "S01": None, "communication:empathy": 4},
            {"H01": 1, "E01": 0, "S01": None, "communication:empathy": 2}]
    v = metrics.variance(runs)
    assert v["unstable"] == ["E01", "communication:empathy"]
    assert v["point_ranges"]["Empathy"] == (0, 1) and v["point_ranges"]["Structure"] == (0, 0)
    assert v["score_ranges"] == {"communication:empathy": (2, 4)}
    assert "communication:empathy" in v["too_wide"] and not v["passed"]
    assert metrics.points({"H01": 1, "H02": 0, "H04": None})["History"] == (1, 2)


# The runner end to end

def always_met(case, turns):
    """An insensitive scorer: every applicable item demonstrated, whatever the transcript says."""
    return {i["id"]: None if i["applies"] == "no" else 1 for i in case["items"]}


def failing(case, turns):
    raise RuntimeError("boom")


def results(folder):
    return json.loads((folder / "results.json").read_text(encoding="utf-8"))


def test_the_oracle_passes_the_full_suite(tmp_path):
    assert run.main(["sensitivity", "--scorer", "oracle", "--suite", "full", "--repeats", "2",
                     "--out", str(tmp_path)]) == 0
    data = results(tmp_path)
    assert data["result"]["passed"]
    comparisons = data["result"]["comparisons"]
    assert len(comparisons) == len(VARIANTS) - len(CASES)
    assert all(c["strict"] for c in comparisons)
    assert (tmp_path / "report.md").read_text(encoding="utf-8").startswith("# Sensitivity report: PASS")


def test_an_insensitive_scorer_fails_every_ablation(tmp_path):
    assert run.main(["sensitivity", "--scorer", "test_evaluation_sensitivity:always_met", "--suite", "quick",
                     "--repeats", "1", "--yes", "--out", str(tmp_path)]) == 1
    result = results(tmp_path)["result"]
    checks = {c["check"].split(":")[0]: c["passed"] for c in result["checks"]}
    assert checks["Reference role-plays scored as expected"] and checks["Harmless changes leave the score alone"]
    assert not checks["Ablations"] and not checks["Rule checks from the workbook notes"]
    assert not any(c["passed"] for c in result["comparisons"] if c["kind"] == "ablation")


def test_a_scorer_that_errors_is_reported_not_raised(tmp_path):
    assert run.main(["sensitivity", "--scorer", "test_evaluation_sensitivity:failing", "--suite", "smoke",
                     "--repeats", "1", "--yes", "--out", str(tmp_path)]) == 1
    result = results(tmp_path)["result"]
    assert len(result["unscored"]) == len(suite.select(VARIANTS, "smoke"))
    assert "RuntimeError: boom" in next(iter(result["errors"].values()))[0]


def test_variance_passes_for_the_oracle_and_fails_for_noise(tmp_path):
    assert run.main(["variance", "--scorer", "oracle", "--out", str(tmp_path / "oracle")]) == 0
    assert run.main(["variance", "--scorer", "noisy-oracle:0.2", "--out", str(tmp_path / "noisy")]) == 1
    for case in results(tmp_path / "noisy")["result"]["cases"]:
        assert case["low_agreement"] or case["too_wide"]


def test_paid_scorers_need_yes_and_the_legacy_scorer_cannot_run_sensitivity(capsys):
    assert run.main(["variance", "--scorer", "legacy"]) == 2
    assert "--yes" in capsys.readouterr().err
    assert run.main(["sensitivity", "--scorer", "legacy", "--yes"]) == 2
    assert run.main(["variance", "--scorer", "oracle", "--repeats", "1"]) == 2
    assert run.main(["sensitivity", "--scorer", "no-such-scorer"]) == 2


def test_the_legacy_adapter_flattens_the_current_scorer(monkeypatch):
    from app import scoring

    async def fake(case, turns):
        assert case.checklist == CASES[0].legacy_checklist and turns[0]["role"] == "doctor"
        return {"checklist": [{"name": "Location", "status": "ok"}, {"name": "Drugs", "status": "missed"}],
                "communication": [{"category": "empathy", "score": 4}]}

    monkeypatch.setattr(scoring, "score_roleplay", fake)
    base = BY_ID[f"{CASES[0].id}/base"]
    out = asyncio.run(scorers.Legacy().score(suite.payload(base.case), base.transcript(), base, 0))
    assert out == {"checklist:Location": 1, "checklist:Drugs": 0, "communication:empathy": 4}


def test_export_writes_one_transcript_per_variant(tmp_path):
    assert run.main(["export", "--suite", "smoke", "--out", str(tmp_path)]) == 0
    files = sorted(tmp_path.rglob("*.json"))
    assert len(files) == len(suite.select(VARIANTS, "smoke"))
    data = json.loads(files[0].read_text(encoding="utf-8"))
    assert {"id", "kind", "expect", "expected", "transcript"} <= set(data)
    assert set(data["transcript"][0]) == {"id", "speaker", "seconds", "text"}


def test_catalogue_is_up_to_date():
    written = (suite.HERE / "CATALOGUE.md").read_text(encoding="utf-8")
    assert written == suite.catalogue(CASES) + "\n", "run: python -m eval.evaluation_sensitivity_test.run catalogue"
