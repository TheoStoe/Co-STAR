"""Claude scoring in two passes.

Pass 1 (at end_live): the role-play transcript -> checklist, communication ratings, summary.
Pass 2 (at end_debrief): the debrief transcript -> the students' own reasons for missed items; fair ones become skipped.
Then changeSinceLast is computed and the Feedback is stored. Every failure ends in a stored fallback Feedback.
"""
import asyncio
import json
import logging

import anthropic

from app import config, overview, store

log = logging.getLogger("costar.scoring")

SOURCES = [
    {"area": "History", "basis": "AMBOSS history checklist"},
    {"area": "Communication", "basis": "OSCE global rating, Heidelberg"},
]
COMMUNICATION = ["empathy", "structure", "verbal", "nonVerbal"]
MIN_TURNS, MIN_WORDS = 4, 40  # below this there is too little conversation to score
ATTEMPTS = 2  # the first call and one retry

_pass1: dict[str, asyncio.Task] = {}
_final: dict[str, asyncio.Task] = {}


# Seams for voice: called inside the running event loop, return at once.

def on_live_ended(session_id) -> None:
    if session_id not in _pass1 and store.get_feedback(session_id) is None:
        _pass1[session_id] = asyncio.create_task(_run_pass1(session_id))


def on_debrief_ended(session_id) -> None:
    if session_id not in _final and store.get_feedback(session_id) is None:
        task = asyncio.create_task(_run_final(session_id))
        _final[session_id] = task
        task.add_done_callback(lambda _: _final.pop(session_id, None))


# Passes

async def _run_pass1(session_id) -> tuple[dict, bool]:
    """The draft feedback, and whether Claude scored it (placeholders get no pass 2)."""
    case = _get_case(store.get_session(session_id).case_id)
    turns = store.get_turns(session_id, "live")
    if _too_short(turns):
        log.info("session %s: too little conversation (%d turns), no Claude call", session_id, len(turns))
        return too_short_draft(_names(case)), False
    try:
        return await _with_retry(lambda: _scorer()(case, turns), f"pass 1 {session_id}"), True
    except Exception:
        return failed_draft(_names(case)), False


async def _run_final(session_id) -> None:
    try:
        task = _pass1.get(session_id)
        if task is None:  # end_debrief without end_live, or a restart lost pass 1
            on_live_ended(session_id)
            task = _pass1[session_id]
        draft, scored = await task
        debrief = store.get_turns(session_id, "debrief")
        # a missed red flag is always reported, so the debrief cannot turn it into "skipped"
        missed = [c for c in draft["checklist"] if c["status"] == "missed" and not c["name"].startswith("Red flag: ")]
        if scored and missed and any(t["text"].strip() for t in debrief):
            try:
                answers = await _with_retry(lambda: score_debrief(missed, debrief), f"pass 2 {session_id}")
                draft = apply_debrief(draft, answers)
            except Exception:
                pass  # pass 1 stands on its own; the reasons are a bonus
    except Exception:
        log.exception("session %s: scoring failed, storing the fallback", session_id)
        try:
            draft = failed_draft(_names(_get_case(store.get_session(session_id).case_id)))
        except Exception:
            draft = failed_draft([])
    finally:
        _pass1.pop(session_id, None)
    session = store.get_session(session_id)
    previous = overview.latest_points(session.doctor_device) if session.doctor_device else None
    store.save_feedback(session_id, finalize(session_id, draft, previous))
    log.info("session %s: feedback stored", session_id)


async def _with_retry(make_call, label: str):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return await make_call()
        except Exception as e:
            log.error("%s: attempt %d failed: %s", label, attempt, e)
            if attempt == ATTEMPTS:
                raise


def _get_case(case_id: str):
    from app.cases import get_case  # voice's package; imported late so core runs without it
    return get_case(case_id)


def _rubric():
    """The rubric scorer module when COSTAR_SCORING=rubric, else None (imported late: it imports this module)."""
    if config.SCORING != "rubric":
        return None
    from app import rubric_scoring
    return rubric_scoring


def _scorer():
    return _rubric().score_roleplay if _rubric() else score_roleplay


def _names(case) -> list[str]:
    """The checklist item names of the active scorer, for the placeholders."""
    return _rubric().checklist_names(case) if _rubric() else case.checklist


def _too_short(turns: list[dict]) -> bool:
    words = sum(len(t["text"].split()) for t in turns)
    return len(turns) < MIN_TURNS or words < MIN_WORDS


# Claude

_client: anthropic.AsyncAnthropic | None = None


def _claude() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=config.key("ANTHROPIC_API_KEY"), max_retries=0)  # we retry once
    return _client


async def _ask_json(model: str, system: str, user: str, schema: dict, effort: str, timeout: float) -> dict:
    response = await _claude().with_options(timeout=timeout).beta.messages.create(
        model=model,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # a policy decline is re-run on a fallback model instead of failing
    )
    if response.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"stop_reason {response.stop_reason}")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)


def _obj(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


STYLE = """Write like these examples. Every text sits in a small card on a phone, so keep it this short.
- finding (what the patient said, as a quote): “A few times a week”
- tip for a missed item: "Arm or jaw pain points to angina." / "His wife made him come. Ask why." / "He downplays. Ask pack-years."
- good: "Let him finish" / "Open, then closed questions" / "Short, clear questions" / "Calm pace"
- bad: "Missed “my wife made me come”" / "No summary at the end" / "“Dyspnoea” not explained" / "Interrupted twice"
- quote: Patient: “I wanted to be asked why.”
- summary (2 sentences): "Starting with open questions got Thomas talking. Next time, don't take his answers at face value: ask how much he smokes."
- strength: "Open questions first"
- nextTime: "Ask how much he smokes"
Use curly quotes “…” around anything quoted. Plain English, no medical jargon in tips beyond what a student knows."""

PASS1_SYSTEM = f"""You score a history-taking role-play of medical students. One student is the doctor; the patient is \
played by another student or by an AI. The transcript comes from speech recognition, so expect small errors and \
sometimes a wrong speaker label.

History checklist (AMBOSS): for each item, status "ok" if the doctor asked about it (or the patient told it and the \
doctor followed up), else "missed". An item where the doctor asked but accepted an answer the case says is downplayed \
or false counts as "missed". finding: a short quote (at most 6 words) of what the patient said about the item, or "" \
if nothing. tip: for missed items, one short line on what to ask and why; "" for ok items.

Communication (OSCE global rating, Heidelberg), score 1 to 5 each, with one short "good" and one short "bad" \
(3 to 6 words each) and an optional quote from the transcript ("" if none):
- empathy: noticing worries and feelings, letting the patient finish, picking up hints.
- structure: opening, open then closed questions, logical order, a summary at the end.
- verbal: clear short questions, no unexplained jargon, no leading or double questions.
- nonVerbal: only what audio shows. Judge pace, pauses, interruptions (a patient turn that ends mid-sentence, \
"—"), how long the doctor talks per turn and how much of the talking the doctor does. Do not invent eye contact or posture.

summary: 2 sentences, at most 30 words, speaking to the student ("you"). strength and nextTime: 2 to 6 words each.
If the conversation is very short or off-topic, say so in the summary and score low.

{STYLE}"""


async def score_roleplay(case, turns: list[dict]) -> dict:
    item = _obj({"name": {"type": "string", "enum": list(case.checklist)},
                 "status": {"type": "string", "enum": ["ok", "missed"]},
                 "finding": {"type": "string"}, "tip": {"type": "string"}})
    rating = _obj({"score": {"type": "integer", "enum": [1, 2, 3, 4, 5]}, "good": {"type": "string"},
                   "bad": {"type": "string"}, "quote": {"type": "string"}})
    schema = _obj({"checklist": {"type": "array", "items": item},  # an object per item compiles too large
                   "communication": _obj({c: rating for c in COMMUNICATION}),
                   "summary": {"type": "string"}, "strength": {"type": "string"}, "nextTime": {"type": "string"}})
    user = (f"Case briefing (the patient's full story, including what he hides):\n{case.briefing}\n\n"
            f"Checklist items (one entry each, in this order): {', '.join(case.checklist)}\n\n"
            f"Role-play transcript ([m:ss] from the start):\n{transcript_text(turns)}\n\n"
            f"Timing: {timing_text(turns)}")
    data = await _ask_json(config.SCORING_MODEL, PASS1_SYSTEM, user, schema, "medium", 180)
    return parse_pass1(case.checklist, data)


def parse_pass1(items: list[str], data: dict) -> dict:
    by_name = {c["name"]: c for c in data["checklist"]}
    checklist = []
    for name in items:
        c = by_name.get(name) or {"status": "missed", "finding": "", "tip": ""}
        status = c["status"] if c["status"] in ("ok", "missed") else "missed"
        checklist.append({"name": name, "status": status, "finding": quoted(c["finding"]), "studentAnswer": None,
                          "tip": (c["tip"].strip() or None) if status == "missed" else None})
    communication = []
    for category in COMMUNICATION:
        r = data["communication"][category]
        communication.append({"category": category, "score": min(5, max(1, int(r["score"]))),
                              "good": r["good"].strip(), "bad": r["bad"].strip(), "quote": r["quote"].strip() or None})
    return {"checklist": checklist, "communication": communication, "summary": data["summary"].strip(),
            "strength": data["strength"].strip(), "nextTime": data["nextTime"].strip()}


PASS2_SYSTEM = f"""After a history-taking role-play the students talked it over (the debrief). You get the items the \
doctor missed and the debrief transcript. For each missed item:
- studentAnswer: the doctor student's own reason for not asking, in their own words, shortened to at most 6 words \
(never words they did not say); "" if they gave no reason for this item.
- status: "skipped" only if the reason is fair for this visit (the item is really not needed yet, or there was no \
time for a low-priority item); otherwise "missed". Forgetting, or believing a downplaying patient, is not fair.
- tip: keep the given tip unless the reason changes it; for skipped items start with "Fair." or "Fine.", \
e.g. "Fair. Ask before prescribing.", "Fine. Weight loss if time allows."

{STYLE}"""


async def score_debrief(missed: list[dict], debrief: list[dict]) -> dict:
    item = _obj({"name": {"type": "string", "enum": [c["name"] for c in missed]}, "studentAnswer": {"type": "string"},
                 "status": {"type": "string", "enum": ["missed", "skipped"]}, "tip": {"type": "string"}})
    schema = _obj({"items": {"type": "array", "items": item}})
    items = "\n".join(f"- {c['name']}: tip so far “{c['tip'] or ''}”" for c in missed)
    user = f"Missed items:\n{items}\n\nDebrief transcript:\n{transcript_text(debrief)}"
    data = await _ask_json(config.DEBRIEF_SCORING_MODEL, PASS2_SYSTEM, user, schema, "low", 60)
    return {a["name"]: a for a in data["items"]}


def apply_debrief(draft: dict, answers: dict) -> dict:
    checklist = []
    for c in draft["checklist"]:
        a = answers.get(c["name"]) if c["status"] == "missed" else None
        if a:
            answer = quoted(a.get("studentAnswer", ""))
            status = a.get("status") if answer and a.get("status") in ("missed", "skipped") else "missed"
            c = {**c, "status": status, "studentAnswer": answer, "tip": a.get("tip", "").strip() or c["tip"]}
        checklist.append(c)
    return {**draft, "checklist": checklist}


# Texts and fallbacks

def quoted(text: str) -> str | None:
    text = (text or "").strip().strip('"\'“”‘’').strip()
    return f"“{text}”" if text else None


def transcript_text(turns: list[dict]) -> str:
    def stamp(s):
        s = int(s or 0)
        return f"{s // 60}:{s % 60:02d}"
    names = {"doctor": "Doctor", "patient": "Patient"}
    return "\n".join(f"[{stamp(t['atSeconds'])}] {names.get(t['role'], 'Unknown')}: {t['text']}" for t in turns) \
        or "(nothing was said)"


def timing_text(turns: list[dict]) -> str:
    parts = []
    for role in ("doctor", "patient"):
        mine = [len(t["text"].split()) for t in turns if t["role"] == role]
        if mine:
            parts.append(f"{role} {len(mine)} turns, {sum(mine)} words, {sum(mine) / len(mine):.0f} words per turn")
    length = int(turns[-1]["atSeconds"] or 0) if turns else 0
    return f"{length // 60}:{length % 60:02d} long; " + "; ".join(parts)


def _placeholder(items: list[str], summary: str, strength: str, next_time: str, bad: str) -> dict:
    return {
        "checklist": [{"name": n, "status": "missed", "finding": None, "studentAnswer": None, "tip": None}
                      for n in items],
        "communication": [{"category": c, "score": 1, "good": "—", "bad": bad, "quote": None} for c in COMMUNICATION],
        "summary": summary, "strength": strength, "nextTime": next_time,
    }


def too_short_draft(items: list[str]) -> dict:
    return _placeholder(items, "There was too little conversation to score. Next time, take the full history "
                               "before you end.", "You started a case", "Talk for the full case", "Too little to judge")


def failed_draft(items: list[str]) -> dict:
    return _placeholder(items, "Automatic scoring failed this time, so these scores are placeholders. "
                               "Your conversation was saved.", "You finished a case", "Try the case again",
                        "Not scored")


def finalize(session_id: str, draft: dict, previous_points: int | None) -> dict:
    sources = _rubric().SOURCES if _rubric() else SOURCES
    feedback = {"sessionID": session_id, **draft, "changeSinceLast": 0, "sources": sources}
    if previous_points is not None:
        feedback["changeSinceLast"] = overview.total(feedback) - previous_points
    return feedback
