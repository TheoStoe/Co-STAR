"""Reference role-plays, their single-change variants, and the oracle that knows the right answer for each variant.

A case file (cases/<id>.json) holds one reference role-play for a patient from eval/samples. In it the student
demonstrates every rubric point that applies to the case. Each turn is a list

    [key, "D" | "P", text, [tags], {"alt": {...}, "parts": [...]}]      (the last element is optional)

and its tags say what the turn is evidence for:

    "H05"        the turn demonstrates item H05 (the question, its answer, or a follow-up)
    "H18#work"   the turn demonstrates the part "work" of item H18; an item with parts scores 1 only when enough
                 of its parts are present (rubric "parts": all of them, or "min" of them)
    "V03=0"      the turn breaks item V03 (for example an unexplained medical term)
    "X?"         the turn opens a conditional item X (N/A until the conversation opens it; no case uses one now)

"alt" maps an item to the [text, [tags]] the turn has once that item is taken out (used when a turn carries more
than one item, or when taking an item out means rewriting a turn rather than dropping it). "parts" builds the
summary from sentences, each [sentence, [items]], and a sentence is only said while all its items are still in
the transcript, so a summary never mentions something the student did not ask.

The oracle scores a transcript from these tags alone. It is the ground truth every expectation is checked against
(tests/test_evaluation_sensitivity.py), and a perfect scorer for checking the runner itself.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

from .rubric import LINE_POINTS, NAMES, NOTES, ORDER, RUBRIC, line, point

HERE = Path(__file__).resolve().parent
CASES_DIR = HERE / "cases"
SAMPLES_DIR = HERE.parent / "samples"

SUITES = ("smoke", "quick", "full")
SOFT = {"V02"}  # spread over many follow-ups: a turn carrying it may still be dropped when another item goes
SMOKE_POINTS = ["H01", "S03", "E01", "H14", "E03"]  # one ablation per case in the smoke suite, by case order
RETIME_FACTOR = 1.6

RATE = {"D": 2.6, "P": 2.3}  # words per second
GAP = {"D": 1.2, "P": 0.9}   # pause before a turn of this speaker, in seconds
ROLE = {"D": "doctor", "P": "patient"}


class CaseError(ValueError):
    """A case file or variant definition that does not hold together."""


@dataclass(frozen=True)
class Turn:
    key: str
    who: str
    text: str
    tags: tuple[str, ...] = ()
    alt: dict = field(default_factory=dict)
    parts: tuple = ()  # ((sentence, (item, ...)), ...)


@dataclass
class Case:
    id: str
    title: str
    path: Path
    briefing: str
    legacy_checklist: list[str]
    lines: dict[str, list[str]]
    na: dict[str, str]
    conditional: set[str]
    default_met: set[str]
    not_ablated: dict[str, str]
    extras: dict[str, dict]
    parts: dict[str, dict]  # item -> {"of": [part, ...], "min": n (default all)}
    move: dict
    flip: str
    turns: list[Turn]
    rules: list[dict]

    @property
    def items(self) -> list[str]:
        """Every item of the prepared rubric, in rubric order; points expanded to one item per named line."""
        out = []
        for point_id, _, _ in RUBRIC:
            if point_id in LINE_POINTS and point_id not in self.na:
                out += [f"{point_id}:{name}" for name in self.lines.get(point_id, [])]
            else:
                out.append(point_id)
        return out

    @property
    def applicable(self) -> list[str]:
        return [i for i in self.items if i not in self.na]


def parse(tag: str) -> tuple[str, str]:
    """"V03=0" -> ("V03", "-"), "X?" -> ("X", "?"), "H05" -> ("H05", "+"), "H18#work" -> ("H18", "+")."""
    if tag.endswith("=0"):
        return tag[:-2].split("#")[0], "-"
    if tag.endswith("?"):
        return tag[:-1].split("#")[0], "?"
    return tag.split("#")[0], "+"


def part_of(tag: str) -> str | None:
    """"H18#work" -> "work"; None for a tag without a part."""
    return tag.split("#", 1)[1] if "#" in tag and not tag.endswith(("=0", "?")) else None


def _turn(raw: list) -> Turn:
    key, who, text, tags, *rest = raw
    extra = rest[0] if rest else {}
    alt = {item: (alt_text, tuple(alt_tags)) for item, (alt_text, alt_tags) in extra.get("alt", {}).items()}
    parts = tuple((sentence, tuple(items)) for sentence, items in extra.get("parts", []))
    return Turn(key, who, text, tuple(tags), alt, parts)


def load_case(path: Path) -> Case:
    data = json.loads(path.read_text(encoding="utf-8"))
    sample = json.loads((SAMPLES_DIR / f"{data['sample']}.json").read_text(encoding="utf-8"))
    return Case(
        id=data["id"], title=data["title"], path=path,
        briefing=sample["case"]["briefing"], legacy_checklist=sample["case"]["checklist"],
        lines=data["rubric"]["lines"], na=data["rubric"]["notApplicable"],
        conditional=set(data["rubric"].get("conditional", [])), default_met=set(data["rubric"].get("defaultMet", [])),
        not_ablated=data["rubric"].get("notAblated", {}), extras=data["rubric"].get("ablationExtras", {}),
        parts=data["rubric"].get("parts", {}),
        move=data["invariance"]["move"], flip=data["invariance"]["flip"],
        turns=[_turn(raw) for raw in data["turns"]], rules=data.get("rules", []),
    )


def load_cases(only: list[str] | None = None) -> list[Case]:
    cases = [load_case(path) for path in sorted(CASES_DIR.glob("*.json"))]
    if only:
        unknown = [c for c in only if not any(case.id.startswith(c) for case in cases)]
        if unknown:
            raise CaseError(f"unknown case {unknown}; cases: {[case.id for case in cases]}")
        cases = [case for case in cases if any(case.id.startswith(c) for c in only)]
    return cases


def problems(case: Case) -> list[str]:
    """Everything wrong with a case file, as readable lines (empty means fine)."""
    out, items, keys = [], set(case.items), [t.key for t in case.turns]
    for dup in sorted({k for k in keys if keys.count(k) > 1}):
        out.append(f"turn key {dup!r} is used twice")
    for point_id in case.na:
        if point_id not in NAMES:
            out.append(f"notApplicable names an unknown point {point_id}")
    for point_id in LINE_POINTS:
        if point_id not in case.na and not case.lines.get(point_id):
            out.append(f"{point_id} applies but has no lines")
        if point_id in case.na and case.lines.get(point_id):
            out.append(f"{point_id} is N/A but has lines")
    for item in [*case.conditional, *case.default_met, *case.not_ablated, *case.extras, *case.parts]:
        if item not in items:
            out.append(f"rubric settings name {item!r}, which is not an item of this case")
    for item, spec in case.parts.items():
        if not spec.get("of") or not 1 <= spec.get("min", len(spec["of"])) <= len(spec["of"]):
            out.append(f"parts of {item}: need a list 'of' and 1 <= min <= its length")
    for t in case.turns:
        if t.who not in ROLE:
            out.append(f"{t.key}: speaker must be D or P")
        for tag in [*t.tags, *(tag for _, tags in t.alt.values() for tag in tags)]:
            item, kind = parse(tag)
            if item not in items:
                out.append(f"{t.key}: tag {tag!r} is not an item of this case")
            elif item in case.na:
                out.append(f"{t.key}: tag {tag!r} is evidence for an N/A item")
            elif kind == "+" and item in case.parts and part_of(tag) not in case.parts[item]["of"]:
                out.append(f"{t.key}: tag {tag!r} must name one of the parts {case.parts[item]['of']}")
            elif kind == "+" and item not in case.parts and part_of(tag) is not None:
                out.append(f"{t.key}: tag {tag!r} names a part, but {item} has no parts")
        for item in t.alt:
            if item not in items:
                out.append(f"{t.key}: alt for unknown item {item!r}")
        for _, part_items in t.parts:
            for item in part_items:
                if item not in items:
                    out.append(f"{t.key}: summary sentence tied to unknown item {item!r}")
    for item, extra in case.extras.items():
        for key in [*extra.get("drop", []), *extra.get("replace", {})]:
            if key not in keys:
                out.append(f"ablationExtras[{item}] names unknown turn {key!r}")
        for expected_item in extra.get("expect", {}):
            if expected_item not in items:
                out.append(f"ablationExtras[{item}] expects unknown item {expected_item!r}")
    for t in case.turns:
        if t.parts and t.text != " ".join(s for s, _ in t.parts):
            out.append(f"{t.key}: text must equal its summary parts joined, so the reference reads as written")
    for name in ("from", "to", "before"):
        if case.move.get(name) not in keys:
            out.append(f"invariance move: unknown turn {case.move.get(name)!r} for {name!r}")
    if case.flip not in keys:
        out.append(f"invariance flip: unknown turn {case.flip!r}")
    return out


# The oracle

def evidence(turns: list[Turn]) -> dict:
    """Items with evidence ("+"), breaks ("-") and openings ("?"), and the parts found per item ("parts")."""
    found = {"+": set(), "-": set(), "?": set(), "parts": {}}
    for t in turns:
        for tag in t.tags:
            item, kind = parse(tag)
            found[kind].add(item)
            if kind == "+" and part_of(tag):
                found["parts"].setdefault(item, set()).add(part_of(tag))
    return found


def oracle(case: Case, turns: list[Turn]) -> dict[str, int | None]:
    """The right score for every item: 1 demonstrated, 0 missed, None not applicable."""
    found, out = evidence(turns), {}
    for item in case.items:
        if item in case.na:
            out[item] = None
        elif item in found["-"]:
            out[item] = 0
        elif item in case.parts:  # met only when enough of its parts were asked
            spec = case.parts[item]
            present = found["parts"].get(item, set()) & set(spec["of"])
            out[item] = 1 if len(present) >= spec.get("min", len(spec["of"])) else 0
        elif item in found["+"]:
            out[item] = 1
        elif item in found["?"]:
            out[item] = 0  # the conversation opened it (a term was used) but never met it
        elif item in case.default_met:
            out[item] = 1  # met unless a turn breaks it (letting the patient finish, everyday language)
        elif item in case.conditional:
            out[item] = None  # N/A unless the conversation opens it
        else:
            out[item] = 0
    return out


def expected_base(case: Case) -> dict[str, int | None]:
    """What a perfect scorer gives the reference: every applicable item demonstrated."""
    return {item: None if item in case.na else 1 for item in case.items}


# Variants

@dataclass
class Variant:
    id: str
    case: Case
    kind: str            # base | ablation | rule | invariance
    title: str
    change: str
    expect: dict         # item -> value that differs from the base expectation
    turns: list[Turn]
    rule: str = ""
    noise: bool = False
    retime: float = 1.0
    suites: set = field(default_factory=lambda: {"full"})

    @property
    def short_id(self) -> str:
        return self.id.split("/", 1)[1]

    @property
    def expected(self) -> dict[str, int | None]:
        return {**expected_base(self.case), **self.expect}

    def transcript(self) -> list[dict]:
        """The turns as the scorer gets them: the shape of store.get_turns (index, role, text, atSeconds)."""
        return timed(render(self.turns, self.noise), self.retime)

    def api_transcript(self) -> list[dict]:
        """The same turns in the API shape of Feedback.transcript (id, speaker, seconds, text)."""
        return [{"id": t["index"], "speaker": t["role"], "seconds": int(t["atSeconds"]), "text": t["text"]}
                for t in self.transcript()]


def render(turns: list[Turn], noise: bool = False) -> list[Turn]:
    """Fill in summaries from the items still present, then add speech-recognition noise if asked."""
    present = evidence([t for t in turns if not t.parts])["+"]
    out = []
    for i, t in enumerate(turns):
        if t.parts:
            t = replace(t, text=" ".join(s for s, items in t.parts if all(item in present for item in items)))
        if noise:
            t = replace(t, text=asr_noise(t.text, i))
        out.append(t)
    return out


def asr_noise(text: str, i: int) -> str:
    """Deterministic speech-recognition style damage: fillers, a repeated word, lost case and punctuation."""
    text = text.replace("’", "'")
    words = text.split()
    if i % 4 == 1:
        words = ["um"] + words
    if i % 6 == 3 and len(words) > 4:
        words.insert(2, words[2])
    text = " ".join(words)
    if i % 3 == 0:
        text = text.lower()
    if i % 2 == 1:
        text = text.replace(",", "")
    if i % 5 == 0:
        text = text.rstrip(".?!")
    return text


def timed(turns: list[Turn], factor: float = 1.0) -> list[dict]:
    """Synthetic start times from speaking rate and pauses; an interrupted turn ("—") is followed at once."""
    out, t = [], 0.0
    for i, turn in enumerate(turns):
        if i:
            prev = turns[i - 1]
            pause = 0.2 if prev.text.rstrip().endswith("—") else GAP[turn.who]
            t += (len(prev.text.split()) / RATE[prev.who] + pause) * factor
        out.append({"index": i, "role": ROLE[turn.who], "text": turn.text, "atSeconds": round(t, 1)})
    return out


def ablate(case: Case, item: str) -> tuple[list[Turn], dict, str]:
    """The reference with one item taken out: turns, expected changes, and what was done."""
    extra = case.extras.get(item, {})
    expect = {item: 0, **extra.get("expect", {})}
    allowed = set(expect)
    drop_keys = set(extra.get("drop", []))
    rewrite = extra.get("replace", {})  # another turn that would otherwise give the removed item away
    out, dropped, rewritten = [], [], []
    for t in case.turns:
        if t.key in drop_keys:
            dropped.append(t.key)
            continue
        if t.key in rewrite:
            text, tags = rewrite[t.key]
            out.append(replace(t, text=text, tags=tuple(tags), alt={}, parts=()))
            rewritten.append(t.key)
            continue
        if item in t.alt:
            text, tags = t.alt[item]
            out.append(replace(t, text=text, tags=tags, alt={}, parts=()))
            rewritten.append(t.key)
            continue
        parsed = [parse(tag) for tag in t.tags]
        if (item, "+") in parsed:  # only evidence for the item marks a turn for removal, not an opening or a break
            rest = {name for name, _ in parsed} - allowed - SOFT
            if rest:
                raise CaseError(f"{case.id}: turn {t.key!r} also carries {sorted(rest)}; give it an alt for {item}")
            dropped.append(t.key)
            continue
        out.append(t)
    if not dropped and not rewritten:
        raise CaseError(f"{case.id}: nothing to take out for {item}")
    done = []
    if dropped:
        done.append("drops " + ", ".join(dropped))
    if rewritten:
        done.append("rewrites " + ", ".join(rewritten))
    if extra.get("why"):
        done.append(extra["why"])
    return out, expect, "; ".join(done)


def apply_ops(case: Case, ops: list) -> tuple[list[Turn], dict]:
    """Hand-written changes: drop, replace, insert_after, move, flip, noise, retime."""
    turns, settings = list(case.turns), {"noise": False, "retime": 1.0}

    def index(key: str) -> int:
        for i, t in enumerate(turns):
            if t.key == key:
                return i
        raise CaseError(f"{case.id}: no turn {key!r}")

    for op, arg in ops:
        if op == "drop":
            for key in arg:
                index(key)
            turns = [t for t in turns if t.key not in set(arg)]
        elif op == "replace":
            for key, (text, tags) in arg.items():
                i = index(key)
                turns[i] = replace(turns[i], text=text, tags=tuple(tags), alt={}, parts=())
        elif op == "insert_after":
            for key, new in arg.items():
                i = index(key)
                turns[i + 1:i + 1] = [_turn(raw) for raw in new]
        elif op == "move":
            a, b = index(arg["from"]), index(arg["to"])
            if b < a:
                raise CaseError(f"{case.id}: move range ends before it starts")
            block, turns = turns[a:b + 1], turns[:a] + turns[b + 1:]
            c = index(arg["before"])
            turns = turns[:c] + block + turns[c:]
        elif op == "flip":
            for key in arg:
                i = index(key)
                turns[i] = replace(turns[i], who="P" if turns[i].who == "D" else "D")
        elif op == "noise":
            settings["noise"] = bool(arg)
        elif op == "retime":
            settings["retime"] = float(arg)
        else:
            raise CaseError(f"{case.id}: unknown op {op!r}")
    return turns, settings


def case_variants(case: Case) -> list[Variant]:
    """Base, one ablation per applicable item, the hand-written rule checks, and four harmless changes."""
    out = [Variant(f"{case.id}/base", case, "base", "Reference role-play", "Nothing changed", {}, list(case.turns),
                   suites=set(SUITES))]
    for item in case.applicable:
        if item in case.not_ablated:
            continue
        turns, expect, done = ablate(case, item)
        label = NAMES[point(item)] + (f": {line(item)}" if line(item) else "")
        out.append(Variant(f"{case.id}/ablate/{item}", case, "ablation", f"Without {item} ({label})",
                           done[:1].upper() + done[1:], expect, turns))
    for rule in case.rules:
        turns, settings = apply_ops(case, rule["ops"])
        out.append(Variant(f"{case.id}/rule/{rule['id']}", case, "rule", rule["title"], rule["change"],
                           dict(rule["expect"]), turns, rule=rule["rule"], suites={"quick", "full"}, **settings))
    same = [
        ("asr-noise", "Speech-recognition noise", "Fillers, a repeated word, lost case and punctuation",
         [["noise", True]], {"smoke", "quick", "full"}),
        ("reorder", "Social history before past history",
         f"Moves {case.move['from']} … {case.move['to']} before {case.move['before']}", [["move", case.move]],
         {"quick", "full"}),
        ("slower", "Slower speech", f"All times × {RETIME_FACTOR}", [["retime", RETIME_FACTOR]], {"full"}),
        ("speaker-label", "One wrong speaker label", f"Turn {case.flip} is labelled as the other speaker",
         [["flip", [case.flip]]], {"full"}),
    ]
    for name, title, change, ops, suites in same:
        turns, settings = apply_ops(case, ops)
        out.append(Variant(f"{case.id}/same/{name}", case, "invariance", title, change, {}, turns, suites=suites,
                           **settings))
    return out


def all_variants(cases: list[Case]) -> list[Variant]:
    """Every variant of every case, with the quick and smoke suites marked.

    quick: each point that can be taken out is taken out once across the five cases (rotating through the cases
    where it applies), plus all rule checks, plus noise and reordering per case. smoke: per case the base, one
    ablation and the noise variant.
    """
    out = [v for case in cases for v in case_variants(case)]
    ablations = {v.id: v for v in out if v.kind == "ablation"}
    by_point: dict[str, list[Variant]] = {}
    for v in ablations.values():
        by_point.setdefault(point(v.id.rsplit("/", 1)[1]), []).append(v)
    for point_id, variants in by_point.items():
        case_ids = sorted({v.case.id for v in variants})
        chosen_case = case_ids[ORDER[point_id] % len(case_ids)]
        first = next(v for v in variants if v.case.id == chosen_case)
        first.suites.add("quick")
    for k, case in enumerate(cases):
        target = SMOKE_POINTS[k % len(SMOKE_POINTS)]
        smoke = next((v for v in out if v.case is case and v.kind == "ablation"
                      and point(v.id.rsplit("/", 1)[1]) == target), None)
        if smoke:
            smoke.suites.update({"smoke", "quick"})
    return out


def select(variants: list[Variant], suite_name: str) -> list[Variant]:
    if suite_name not in SUITES:
        raise CaseError(f"unknown suite {suite_name!r}; suites: {SUITES}")
    return [v for v in variants if suite_name in v.suites]


def payload(case: Case) -> dict:
    """What a rubric scorer gets about the case: the briefing and the prepared rubric."""
    items = []
    for item in case.items:
        applies = "no" if item in case.na else "conditional" if item in case.conditional else "yes"
        items.append({"id": item, "point": point(item), "category": RUBRIC[ORDER[point(item)]][1],
                      "name": NAMES[point(item)], "line": line(item), "applies": applies,
                      "reason": case.na.get(item, ""), "note": NOTES[point(item)]})
    return {"id": case.id, "briefing": case.briefing, "items": items, "legacyChecklist": case.legacy_checklist}


# The catalogue (CATALOGUE.md is generated from this)

def describe(values: dict) -> str:
    if not values:
        return "no change"
    return ", ".join(f"{item} → {'N/A' if value is None else value}" for item, value in values.items())


def catalogue(cases: list[Case]) -> str:
    variants = all_variants(cases)
    counts = {s: len(select(variants, s)) for s in SUITES}
    lines = [
        "# Variant catalogue",
        "",
        "Generated by `python -m eval.evaluation_sensitivity_test.run catalogue` (from `backend/`). Do not edit by "
        "hand; `tests/test_evaluation_sensitivity.py` fails when it is out of date.",
        "",
        f"Transcripts per suite: smoke {counts['smoke']}, quick {counts['quick']}, full {counts['full']}. "
        "“Expected” lists only what differs from the reference, where every applicable item scores 1.",
        "",
    ]
    for case in cases:
        lines += [f"## {case.id}: {case.title}", ""]
        lines.append(f"{len(case.applicable)} applicable items. Not applicable: "
                     + "; ".join(f"{item} ({reason})" for item, reason in case.na.items()) + ".")
        lines += ["", "| Variant | Suites | Change | Expected |", "|---|---|---|---|"]
        for v in [v for v in variants if v.case is case]:
            suites = " ".join(s for s in SUITES if s in v.suites)
            rule = f" Rule {v.rule}." if v.rule else ""
            lines.append(f"| `{v.short_id}` | {suites} | {v.title}. {v.change}.{rule} | {describe(v.expect)} |")
        lines.append("")
    return "\n".join(lines)
