"""Majority vote over repeated runs, agreement, the comparisons and the pass criteria. Pure functions only."""
from __future__ import annotations

from collections import Counter

from .rubric import CATEGORIES, CATEGORY_OF, point

TIE = "tie"          # no single most common value across the repeats
MISSING = "missing"  # the scorer returned nothing for this item

# Pass criteria (README "Pass criteria" explains each)
MIN_AGREEMENT = 0.8          # variance: per item, share of repeats that agree with the majority
MAX_POINTS_RANGE = 1         # variance: points earned per category may differ by at most 1 between repeats
MAX_TOTAL_RANGE = 2          # variance: total points earned may differ by at most 2 between repeats
MAX_SCORE_RANGE = 1          # variance: any numeric 1–5 rating may differ by at most 1 between repeats
MIN_BASE_ACCURACY = 0.9      # sensitivity: reference role-plays, share of items scored as expected
MIN_ABLATION_PASS = 0.9      # sensitivity: share of ablations that pass
TOLERATED_COLLATERAL = 1     # sensitivity: other items allowed to change in a passing variant


def majority(values: list) -> tuple[object, float]:
    """The most common value and the share of runs that gave it; TIE when two values are equally common."""
    if not values:
        return MISSING, 0.0
    ranked = Counter(values).most_common()
    share = ranked[0][1] / len(values)
    if len(ranked) > 1 and ranked[1][1] == ranked[0][1]:
        return TIE, share
    return ranked[0][0], share


def vote(runs: list[dict]) -> dict[str, dict]:
    """Per key: the majority value, its agreement, and all values, over the runs that did not fail."""
    keys = sorted({k for run in runs for k in run})
    out = {}
    for key in keys:
        values = [run.get(key, MISSING) for run in runs]
        value, agreement = majority(values)
        out[key] = {"value": value, "agreement": agreement, "values": values}
    return out


def majority_values(votes: dict[str, dict]) -> dict:
    return {key: v["value"] for key, v in votes.items()}


def is_rubric_key(key: str) -> bool:
    return point(key) in CATEGORY_OF


def points(values: dict) -> dict[str, tuple[int, int]]:
    """(earned, applicable) per rubric category: 1 earns a point, None is not applicable."""
    out = {category: [0, 0] for category in CATEGORIES}
    for key, value in values.items():
        if not is_rubric_key(key) or value is None:
            continue
        cell = out[CATEGORY_OF[point(key)]]
        cell[1] += 1
        cell[0] += 1 if value == 1 else 0
    return {category: (earned, applicable) for category, (earned, applicable) in out.items()}


def compare(variant: dict, base: dict, expected: dict, targets: list[str]) -> dict:
    """Did the targets get their expected value, and which other items moved away from the base run?"""
    rows = {t: {"expected": expected[t], "got": variant.get(t, MISSING)} for t in targets}
    hit = all(row["expected"] == row["got"] for row in rows.values())
    collateral = sorted(k for k in expected if k not in targets and variant.get(k, MISSING) != base.get(k, MISSING))
    return {"hit": hit, "targets": rows, "collateral": collateral,
            "strict": hit and not collateral, "passed": hit and len(collateral) <= TOLERATED_COLLATERAL}


def accuracy(values: dict, expected: dict) -> tuple[float, list[str]]:
    wrong = sorted(k for k, v in expected.items() if values.get(k, MISSING) != v)
    return (1 - len(wrong) / len(expected)) if expected else 1.0, wrong


def variance(runs: list[dict]) -> dict:
    """How much repeated scoring of one transcript differs. Works for rubric items and for other keys."""
    votes = vote(runs)
    unstable = {k: v for k, v in votes.items() if v["agreement"] < 1}
    numeric = {}
    for key, v in votes.items():
        nums = [x for x in v["values"] if isinstance(x, (int, float)) and not isinstance(x, bool)]
        if nums and max(nums) > 1:  # a 1–5 rating, not a 0/1 item
            numeric[key] = (min(nums), max(nums))
    per_run = [points(run) for run in runs]
    ranges = {}
    if any(is_rubric_key(k) for k in votes):
        for category in CATEGORIES:
            earned = [p[category][0] for p in per_run]
            ranges[category] = (min(earned), max(earned))
        totals = [sum(p[c][0] for c in CATEGORIES) for p in per_run]
        ranges["Total"] = (min(totals), max(totals))
    low = [k for k, v in votes.items() if v["agreement"] < MIN_AGREEMENT]
    wide = [k for k, (a, b) in ranges.items() if b - a > (MAX_TOTAL_RANGE if k == "Total" else MAX_POINTS_RANGE)]
    wide += [k for k, (a, b) in numeric.items() if b - a > MAX_SCORE_RANGE]
    return {"runs": len(runs), "votes": votes, "unstable": sorted(unstable), "low_agreement": sorted(low),
            "point_ranges": ranges, "score_ranges": numeric, "too_wide": sorted(wide),
            "min_agreement": min((v["agreement"] for v in votes.values()), default=1.0),
            "passed": not low and not wide}
