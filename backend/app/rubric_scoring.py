"""Scoring on the 32-point history-taking rubric (evaluation_criteria workbook): one Claude call, 1 or 0 per item.

score() is the scorer the sensitivity test calls (eval/evaluation_sensitivity_test, --scorer app.rubric_scoring:score).
score_roleplay() gives the same draft as scoring.score_roleplay, so the app and the Overview need no change:
the History items become the checklist, and the Empathy, Verbal and Structure points become the 1-5 ratings.
"""
from app import config, scoring
from eval.evaluation_sensitivity_test.rubric import LINE_POINTS, NOTES, RUBRIC

SOURCES = [
    {"area": "History", "basis": "AMBOSS history checklist"},
    {"area": "History, communication", "basis": "DEGAM S1 guideline, AWMF 053-065"},
    {"area": "Communication", "basis": "OSCE global rating, Heidelberg"},
]
RATED = {"empathy": "Empathy", "structure": "Structure", "verbal": "Verbal communication"}  # rating from points
RED_FLAG = "Red flag: "  # checklist name prefix; scoring.py never lets the debrief turn these into "skipped"

SYSTEM = f"""You score a history-taking role-play of medical students against a fixed rubric. One student is the \
doctor; the patient is played by another student or by an AI. The transcript comes from speech recognition, so expect \
fillers, repeated words, missing punctuation and sometimes a wrong speaker label. Judge what was said, not how it is \
written.

Rubric items: each has an id, a name and a note on how to award it. Answer every item with met true or false.
- true: the doctor demonstrated the item. Follow the item's note exactly; it wins over your own opinion.
- A fact the patient volunteered counts only when the doctor confirmed or explored it.
- Judge each item on its own. A question earns only the items it really covers, and a missed item never lowers \
another item.
- The order of the questions and the speed of speech do not matter.
- An item with a name in square brackets is about the one feature named after the colon, and nothing else.
- N01 (let the patient finish) and V03 (plain language) are true unless the transcript shows the doctor breaking \
them: the doctor cuts off a patient turn (it ends mid-sentence, "—"), or the doctor uses a medical term or \
abbreviation and does not explain it.
finding: a short quote (at most 6 words) of what the patient said about the item, or "" if nothing. tip: for an item \
that is false, one short line on what to ask and why; "" for an item that is true.

Communication: for empathy, structure, verbal and nonVerbal give one short "good" and one short "bad" (3 to 6 words \
each) and an optional quote from the transcript ("" if none). nonVerbalScore, 1 to 5: only what audio shows. Judge \
pace, pauses, interruptions, how long the doctor talks per turn and how much of the talking the doctor does. Do not \
invent eye contact or posture.

summary: 2 sentences, at most 30 words, speaking to the student ("you"). strength and nextTime: 2 to 6 words each.
If the conversation is very short or off-topic, say so in the summary.

{scoring.STYLE}"""


def prepare(case) -> dict:
    """What the scorer gets about an app case: the briefing and the prepared rubric (same items as suite.payload)."""
    rubric = getattr(case, "rubric", None)
    if not rubric:
        raise ValueError(f"case {case.id} has no rubric preparation (Case.rubric)")
    na = rubric.get("notApplicable", {})
    items = []
    for point, category, name in RUBRIC:
        lines = rubric["lines"][point] if point in LINE_POINTS and point not in na else [None]
        for line in lines:
            items.append({"id": f"{point}:{line}" if line else point, "point": point, "category": category,
                          "name": name, "line": line, "applies": "no" if point in na else "yes",
                          "reason": na.get(point, ""), "note": NOTES[point]})
    return {"id": case.id, "briefing": case.briefing, "items": items}


def label(item: dict) -> str:
    """The checklist name the app shows: "Location", "Heartburn", "Red flag: sweating"."""
    if not item["line"]:
        return item["name"]
    return RED_FLAG + item["line"] if item["point"] == "H10" else item["line"].capitalize()


def checklist_names(case) -> list[str]:
    return [label(i) for i in prepare(case)["items"] if i["category"] == "History" and i["applies"] != "no"]


async def assess(case: dict, turns: list[dict]) -> tuple[dict, dict]:
    """One Claude call: the points per item (1, 0 or None for not applicable) and Claude's raw answer."""
    asked = [i for i in case["items"] if i["applies"] != "no"]
    text = {"good": {"type": "string"}, "bad": {"type": "string"}, "quote": {"type": "string"}}
    item = scoring._obj({"id": {"type": "string", "enum": [i["id"] for i in asked]}, "met": {"type": "boolean"},
                         "finding": {"type": "string"}, "tip": {"type": "string"}})
    schema = scoring._obj({"items": {"type": "array", "items": item},  # an object per item compiles too large
                           "communication": scoring._obj({c: scoring._obj(text) for c in scoring.COMMUNICATION}),
                           "nonVerbalScore": {"type": "integer", "enum": [1, 2, 3, 4, 5]},
                           "summary": {"type": "string"}, "strength": {"type": "string"},
                           "nextTime": {"type": "string"}})
    rows = "\n".join(f"- {i['id']} | {i['name']}{': ' + i['line'] if i['line'] else ''} | {i['note']}" for i in asked)
    user = (f"Case briefing (the patient's full story):\n{case['briefing']}\n\n"
            f"Rubric items (id | name | note), one entry each, in this order:\n{rows}\n\n"
            f"Role-play transcript ([m:ss] from the start):\n{scoring.transcript_text(turns)}\n\n"
            f"Timing: {scoring.timing_text(turns)}")
    data = await scoring._ask_json(config.SCORING_MODEL, SYSTEM, user, schema, "medium", 180)
    met = {i["id"]: i["met"] for i in data["items"]}
    points = {i["id"]: None if i["applies"] == "no" else int(bool(met.get(i["id"]))) for i in case["items"]}
    return points, data


async def score(case: dict, turns: list[dict]) -> dict:
    """The scorer contract of the sensitivity test: every item id -> 1, 0 or None."""
    return (await assess(case, turns))[0]


def rating(points: dict, items: list[dict], category: str) -> int:
    """Points of one category on the app's 1-5 scale: none met is 1, all met is 5."""
    values = [points[i["id"]] for i in items if i["category"] == category and points[i["id"]] is not None]
    return 1 + int(4 * sum(values) / len(values) + 0.5) if values else 1


async def score_roleplay(case, turns: list[dict]) -> dict:
    """The draft feedback in the shape of scoring.score_roleplay, plus the raw points under "rubric"."""
    prepared = prepare(case)
    points, data = await assess(prepared, turns)
    by_id = {i["id"]: i for i in data["items"]}
    checklist = []
    for i in prepared["items"]:
        if i["category"] != "History" or points[i["id"]] is None:
            continue
        answer = by_id.get(i["id"], {})
        missed = points[i["id"]] == 0
        checklist.append({"name": label(i), "status": "missed" if missed else "ok",
                          "finding": scoring.quoted(answer.get("finding", "")), "studentAnswer": None,
                          "tip": (answer.get("tip", "").strip() or None) if missed else None})
    communication = []
    for category in scoring.COMMUNICATION:
        if category in RATED:
            value = rating(points, prepared["items"], RATED[category])
        else:  # one point (N01) is no scale: Claude rates what audio shows, and a broken N01 caps it at 3
            value = min(5, max(1, int(data["nonVerbalScore"])))
            value = min(value, 3) if points.get("N01") == 0 else value
        r = data["communication"][category]
        communication.append({"category": category, "score": value, "good": r["good"].strip(),
                              "bad": r["bad"].strip(), "quote": r["quote"].strip() or None})
    return {"checklist": checklist, "communication": communication, "summary": data["summary"].strip(),
            "strength": data["strength"].strip(), "nextTime": data["nextTime"].strip(), "rubric": points}
