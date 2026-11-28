"""Run the evaluation sensitivity test. From backend/:

    .venv/bin/python -m eval.evaluation_sensitivity_test.run sensitivity --scorer oracle
    .venv/bin/python -m eval.evaluation_sensitivity_test.run variance --scorer legacy --yes
    .venv/bin/python -m eval.evaluation_sensitivity_test.run --help

Exit code 0: passed. 1: failed the pass criteria. 2: not run (bad arguments, or a paid scorer without --yes).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import metrics, scorers, suite
from .rubric import NAMES, ORDER, point

HERE = Path(__file__).resolve().parent
REPORTS = HERE / "reports"


# Arguments

def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m eval.evaluation_sensitivity_test.run",
        description="Checks that a scorer reacts to single changes in a role-play, ignores harmless ones, and gives "
                    "the same score when it scores the same role-play again. See README.md.")
    sub = parser.add_subparsers(dest="command", required=True)

    def cases_arg(p):
        p.add_argument("--case", action="append", metavar="ID",
                       help="case id or prefix (s1, s3-flank-pain-emily); repeat for more; default all five")

    def scoring_args(p, repeats):
        cases_arg(p)
        p.add_argument("--scorer", default="oracle",
                       help="oracle | noisy-oracle[:rate] | legacy | package.module:function (default oracle)")
        p.add_argument("--repeats", type=int, default=repeats, help=f"scoring runs per transcript (default {repeats})")
        p.add_argument("--concurrency", type=int, default=4, help="scoring calls at the same time (default 4)")
        p.add_argument("--out", type=Path, help="report folder (default reports/<time>-<command>-<scorer>)")
        p.add_argument("--yes", action="store_true", help="run a scorer that calls an API (it costs money)")

    p = sub.add_parser("sensitivity", help="score the variants and compare them with the expectations")
    scoring_args(p, 3)
    p.add_argument("--suite", default="quick", choices=suite.SUITES, help="smoke | quick | full (default quick)")

    p = sub.add_parser("variance", help="score each reference role-play several times and compare the runs")
    scoring_args(p, 5)

    p = sub.add_parser("list", help="list the variants of a suite and what each should change")
    cases_arg(p)
    p.add_argument("--suite", default="quick", choices=suite.SUITES)

    p = sub.add_parser("export", help="write every variant of a suite as a transcript JSON file")
    cases_arg(p)
    p.add_argument("--suite", default="quick", choices=suite.SUITES)
    p.add_argument("--out", type=Path, required=True)

    p = sub.add_parser("catalogue", help="write CATALOGUE.md, the list of every variant and its expected outcome")
    p.add_argument("--out", type=Path, default=HERE / "CATALOGUE.md")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return {"sensitivity": sensitivity, "variance": variance, "list": list_variants, "export": export,
                "catalogue": write_catalogue}[args.command](args)
    except (suite.CaseError, ValueError, ImportError, AttributeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


# Scoring

def normalise(value):
    if value is True:
        return 1
    if value is False:
        return 0
    return value


async def run_all(scorer: scorers.Scorer, variants: list[suite.Variant], repeats: int, concurrency: int):
    """Every variant scored `repeats` times. Returns the successful runs and the errors, per variant id."""
    semaphore, total, done = asyncio.Semaphore(max(1, concurrency)), len(variants) * repeats, [0]

    async def one(variant: suite.Variant, repeat: int):
        async with semaphore:
            try:
                result = await scorer.score(suite.payload(variant.case), variant.transcript(), variant, repeat)
                outcome = ({str(k): normalise(v) for k, v in result.items()}, None)
            except Exception as e:  # one failed call must not stop the run; it is reported
                outcome = (None, f"{type(e).__name__}: {e}")
        done[0] += 1
        if not scorer.offline:
            print(f"\r  scored {done[0]}/{total}", end="" if done[0] < total else "\n", file=sys.stderr, flush=True)
        return variant.id, outcome

    results = await asyncio.gather(*(one(v, r) for v in variants for r in range(repeats)))
    runs = {v.id: [] for v in variants}
    errors = {v.id: [] for v in variants}
    for variant_id, (result, error) in results:
        if error is None:
            runs[variant_id].append(result)
        else:
            errors[variant_id].append(error)
    return runs, errors


def allowed(args, scorer: scorers.Scorer, transcripts: int) -> bool:
    calls = transcripts * args.repeats
    print(f"Plan: {transcripts} transcripts × {args.repeats} repeats = {calls} scoring calls with `{scorer.name}`.")
    if args.repeats < 1:
        print("error: --repeats must be at least 1", file=sys.stderr)
        return False
    if scorer.offline or args.yes:
        return True
    print("This scorer calls an API and costs money. Add --yes to run it.", file=sys.stderr)
    return False


def out_dir(args, scorer: scorers.Scorer) -> Path:
    if args.out:
        return args.out
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return REPORTS / f"{stamp}-{args.command}-{re.sub(r'[^A-Za-z0-9.]+', '-', scorer.name).strip('-')}"


def show(value) -> str:
    return "N/A" if value is None else str(value)


# Sensitivity

def evaluate(variants: list[suite.Variant], runs: dict, errors: dict) -> dict:
    rows = {}
    for v in variants:
        votes = metrics.vote(runs[v.id])
        rows[v.id] = {"variant": v, "votes": votes, "values": metrics.majority_values(votes)}
    bases = {r["variant"].case.id: r for r in rows.values() if r["variant"].kind == "base"}

    base_report, right, total = [], 0, 0
    for case_id, r in bases.items():
        expected = r["variant"].expected
        accuracy, wrong = metrics.accuracy(r["values"], expected)
        right += len(expected) - len(wrong)
        total += len(expected)
        base_report.append({
            "case": case_id, "accuracy": accuracy, "variance": metrics.variance(runs[r["variant"].id]),
            "wrong": [{"item": k, "expected": expected[k], "got": r["values"].get(k, metrics.MISSING),
                       "agreement": r["votes"].get(k, {}).get("agreement", 0.0)} for k in wrong]})

    comparisons = []
    for r in rows.values():
        v = r["variant"]
        if v.kind == "base":
            continue
        result = metrics.compare(r["values"], bases[v.case.id]["values"], v.expected, list(v.expect))
        result.update({"id": v.id, "case": v.case.id, "kind": v.kind, "rule": v.rule, "title": v.title,
                       "change": v.change, "errors": len(errors[v.id]), "runs": len(runs[v.id]),
                       "agreement": {t: r["votes"].get(t, {}).get("agreement", 0.0) for t in v.expect}})
        comparisons.append(result)

    def kind(name):
        return [c for c in comparisons if c["kind"] == name]

    ablations, rules, same = kind("ablation"), kind("rule"), kind("invariance")
    unscored = sorted(v.id for v in variants if not runs[v.id])
    base_accuracy = right / total if total else 1.0
    ablation_share = sum(c["passed"] for c in ablations) / len(ablations) if ablations else 1.0
    checks = [
        {"check": "Reference role-plays scored as expected", "result": f"{base_accuracy:.0%} of items",
         "needed": f"≥ {metrics.MIN_BASE_ACCURACY:.0%}", "passed": base_accuracy >= metrics.MIN_BASE_ACCURACY},
        {"check": f"Ablations: the removed item drops, at most {metrics.TOLERATED_COLLATERAL} other item moves",
         "result": f"{sum(c['passed'] for c in ablations)}/{len(ablations)} ({ablation_share:.0%})",
         "needed": f"≥ {metrics.MIN_ABLATION_PASS:.0%}", "passed": ablation_share >= metrics.MIN_ABLATION_PASS},
        {"check": "Rule checks from the workbook notes", "result": f"{sum(c['passed'] for c in rules)}/{len(rules)}",
         "needed": "all", "passed": all(c["passed"] for c in rules)},
        {"check": "Harmless changes leave the score alone", "result": f"{sum(c['passed'] for c in same)}/{len(same)}",
         "needed": "all", "passed": all(c["passed"] for c in same)},
        {"check": "Every transcript scored at least once", "result": f"{len(unscored)} not scored",
         "needed": "0", "passed": not unscored},
    ]
    by_point = {}
    for c in ablations:
        p = point(next(iter(c["targets"])))
        cell = by_point.setdefault(p, {"tested": 0, "passed": 0, "strict": 0})
        cell["tested"] += 1
        cell["passed"] += c["passed"]
        cell["strict"] += c["strict"]
    return {"checks": checks, "passed": all(c["passed"] for c in checks), "base": base_report,
            "comparisons": comparisons, "points": dict(sorted(by_point.items(), key=lambda kv: ORDER[kv[0]])),
            "unscored": unscored, "errors": {k: v for k, v in errors.items() if v}}


def sensitivity(args) -> int:
    cases = suite.load_cases(args.case)
    variants = suite.select(suite.all_variants(cases), args.suite)
    scorer = scorers.get(args.scorer)
    if not scorer.rubric:
        print(f"error: `{scorer.name}` does not return rubric items, so it cannot run the sensitivity check. "
              "Use it with `variance`, or pass a rubric scorer (see README, Scorer contract).", file=sys.stderr)
        return 2
    if not allowed(args, scorer, len(variants)):
        return 2
    runs, errors = asyncio.run(run_all(scorer, variants, args.repeats, args.concurrency))
    result = evaluate(variants, runs, errors)
    folder = out_dir(args, scorer)
    meta = {"command": "sensitivity", "scorer": scorer.name, "suite": args.suite, "repeats": args.repeats,
            "cases": [c.id for c in cases], "transcripts": len(variants),
            "time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    write(folder, meta, result, {v.id: {"runs": runs[v.id], "errors": errors[v.id]} for v in variants},
          sensitivity_markdown(meta, result))
    print_checks(result["checks"], folder)
    return 0 if result["passed"] else 1


def sensitivity_markdown(meta: dict, result: dict) -> str:
    out = [f"# Sensitivity report: {'PASS' if result['passed'] else 'FAIL'}", "",
           f"Scorer `{meta['scorer']}` · suite {meta['suite']} · {meta['repeats']} repeats · "
           f"{meta['transcripts']} transcripts · {meta['time']}", "",
           "| Check | Result | Needed | |", "|---|---|---|---|"]
    out += [f"| {c['check']} | {c['result']} | {c['needed']} | {'pass' if c['passed'] else '**fail**'} |"
            for c in result["checks"]]
    out += ["", "## Reference role-plays", "",
            "Every applicable item should be 1, every other item N/A. Agreement is the share of repeats that gave "
            "the majority value.", "",
            "| Case | Items as expected | Lowest agreement | Wrong (expected → got) |", "|---|---|---|---|"]
    for b in result["base"]:
        wrong = ", ".join(f"{w['item']} {show(w['expected'])} → {show(w['got'])}" for w in b["wrong"]) or "none"
        out.append(f"| {b['case']} | {b['accuracy']:.0%} | {b['variance']['min_agreement']:.0%} | {wrong} |")

    def table(rows, title, empty):
        lines = ["", f"## {title}", ""]
        if not rows:
            return lines + [empty]
        lines += ["| Variant | Expected → got | Other items that moved | Result |", "|---|---|---|---|"]
        for c in rows:
            targets = ", ".join(f"{t} {show(r['expected'])} → {show(r['got'])}" for t, r in c["targets"].items())
            result_text = "pass" if c["strict"] else "pass (1 moved)" if c["passed"] else "**fail**"
            lines.append(f"| `{c['id']}` | {targets or 'no change'} | {', '.join(c['collateral']) or 'none'} "
                         f"| {result_text} |")
        return lines

    comparisons = result["comparisons"]
    failed = [c for c in comparisons if c["kind"] == "ablation" and not c["strict"]]
    out += table(failed, "Ablations that did not pass cleanly", "Every ablation changed its item and nothing else.")
    out += ["", "## Points", "", "| Point | Name | Ablations | Passed | Clean |", "|---|---|---|---|---|"]
    out += [f"| {p} | {NAMES[p]} | {c['tested']} | {c['passed']} | {c['strict']} |"
            for p, c in result["points"].items()]
    out += table([c for c in comparisons if c["kind"] == "rule"], "Rule checks", "No rule checks in this suite.")
    out += table([c for c in comparisons if c["kind"] == "invariance"], "Harmless changes",
                 "No harmless changes in this suite.")
    if result["errors"]:
        out += ["", "## Scorer errors", ""]
        out += [f"- `{k}`: {len(v)} failed run(s), e.g. {v[0]}" for k, v in result["errors"].items()]
    return "\n".join(out) + "\n"


# Variance

def variance(args) -> int:
    cases = suite.load_cases(args.case)
    variants = [v for v in suite.all_variants(cases) if v.kind == "base"]
    scorer = scorers.get(args.scorer)
    if not allowed(args, scorer, len(variants)):
        return 2
    if args.repeats < 2:
        print("error: variance needs --repeats 2 or more (5 recommended)", file=sys.stderr)
        return 2
    runs, errors = asyncio.run(run_all(scorer, variants, args.repeats, args.concurrency))
    per_case = []
    for v in variants:
        report = metrics.variance(runs[v.id])
        report["case"] = v.case.id
        report["errors"] = errors[v.id]
        if scorer.rubric and runs[v.id]:
            report["accuracy"] = metrics.accuracy(metrics.majority_values(report["votes"]), v.expected)[0]
        report["passed"] = report["passed"] and not errors[v.id] and report["runs"] >= 2
        per_case.append(report)
    passed = all(r["passed"] for r in per_case)
    checks = [{"check": f"{r['case']}: same score on every repeat",
               "result": f"lowest agreement {r['min_agreement']:.0%}"
                         + (f", too wide: {', '.join(r['too_wide'])}" if r["too_wide"] else "")
                         + (f", {len(r['errors'])} errors" if r["errors"] else ""),
               "needed": f"≥ {metrics.MIN_AGREEMENT:.0%}", "passed": r["passed"]} for r in per_case]
    folder = out_dir(args, scorer)
    meta = {"command": "variance", "scorer": scorer.name, "repeats": args.repeats, "cases": [c.id for c in cases],
            "time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    result = {"checks": checks, "passed": passed, "cases": per_case}
    write(folder, meta, result, {v.id: {"runs": runs[v.id], "errors": errors[v.id]} for v in variants},
          variance_markdown(meta, result))
    print_checks(checks, folder)
    return 0 if passed else 1


def variance_markdown(meta: dict, result: dict) -> str:
    out = [f"# Variance report: {'PASS' if result['passed'] else 'FAIL'}", "",
           f"Scorer `{meta['scorer']}` · each reference role-play scored {meta['repeats']} times · "
           f"{meta['time']}", "",
           f"Passing needs every item to agree with its majority in ≥ {metrics.MIN_AGREEMENT:.0%} of the repeats, "
           f"points per category to vary by at most {metrics.MAX_POINTS_RANGE} (total {metrics.MAX_TOTAL_RANGE}), "
           f"and any 1–5 rating by at most {metrics.MAX_SCORE_RANGE}.", "",
           "| Case | Lowest agreement | Unstable items | Too wide | Result |", "|---|---|---|---|---|"]
    for r in result["cases"]:
        out.append(f"| {r['case']} | {r['min_agreement']:.0%} | {len(r['unstable'])} | "
                   f"{', '.join(r['too_wide']) or 'none'} | {'pass' if r['passed'] else '**fail**'} |")
    for r in result["cases"]:
        out += ["", f"## {r['case']}", ""]
        if "accuracy" in r:
            out.append(f"Majority equals the expected value for {r['accuracy']:.0%} of items.")
        if r["point_ranges"]:
            out.append("Points earned per repeat, lowest–highest: "
                       + "; ".join(f"{k} {a}–{b}" for k, (a, b) in r["point_ranges"].items()) + ".")
        if r["score_ranges"]:
            out.append("Ratings per repeat, lowest–highest: "
                       + "; ".join(f"{k} {a}–{b}" for k, (a, b) in r["score_ranges"].items()) + ".")
        if r["unstable"]:
            out += ["", "| Item | Values per repeat | Agreement |", "|---|---|---|"]
            out += [f"| {k} | {', '.join(show(x) for x in r['votes'][k]['values'])} | "
                    f"{r['votes'][k]['agreement']:.0%} |" for k in r["unstable"]]
        else:
            out.append("Every item got the same value on every repeat.")
        if r["errors"]:
            out.append(f"Scorer errors: {len(r['errors'])}, e.g. {r['errors'][0]}")
    return "\n".join(out) + "\n"


# Output

def write(folder: Path, meta: dict, result: dict, raw: dict, markdown: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    data = {"meta": meta, "result": strip(result), "raw": raw}
    (folder / "results.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (folder / "report.md").write_text(markdown, encoding="utf-8")


def strip(value):
    """JSON-safe copy: variants become their ids."""
    if isinstance(value, suite.Variant):
        return value.id
    if isinstance(value, dict):
        return {str(k): strip(v) for k, v in value.items() if k != "variant"}
    if isinstance(value, (list, tuple, set)):
        return [strip(v) for v in value]
    return value


def print_checks(checks: list[dict], folder: Path) -> None:
    for c in checks:
        print(f"  {'PASS' if c['passed'] else 'FAIL'}  {c['check']}: {c['result']} (needed {c['needed']})")
    print(f"Report: {folder / 'report.md'}")


# Listing, export, catalogue

def list_variants(args) -> int:
    variants = suite.select(suite.all_variants(suite.load_cases(args.case)), args.suite)
    for v in variants:
        print(f"{v.id:58} {v.kind:10} {suite.describe(v.expect)}")
    print(f"{len(variants)} transcripts in suite {args.suite}")
    return 0


def export(args) -> int:
    variants = suite.select(suite.all_variants(suite.load_cases(args.case)), args.suite)
    for v in variants:
        path = args.out / v.case.id / (v.short_id.replace("/", "__").replace(":", "-") + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"id": v.id, "case": v.case.id, "kind": v.kind, "title": v.title, "change": v.change, "rule": v.rule,
                "suites": sorted(v.suites), "expect": v.expect, "expected": v.expected,
                "transcript": v.api_transcript()}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(variants)} transcripts to {args.out}")
    return 0


def write_catalogue(args) -> int:
    args.out.write_text(suite.catalogue(suite.load_cases()) + "\n", encoding="utf-8")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
