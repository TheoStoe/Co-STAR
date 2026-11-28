"""Session list and Overview of a device, computed from its finished sessions, merged with a shared demo history.

Period deltas (real sessions present): per category, "from" is the average score of the sessions in the first third
of the period (the oldest session in the period if that third is empty), "to" is the latest session's score.
With only the demo history the stored SampleData periods are returned, since three demo sessions cannot reproduce them.
"""
import logging
from collections import Counter
from datetime import date, datetime, timedelta

from app import config, store

log = logging.getLogger("costar.overview")

CATEGORIES = ["history", "empathy", "structure", "verbal", "nonVerbal"]
MAX_SCORES = {"history": 10, "empathy": 5, "structure": 5, "verbal": 5, "nonVerbal": 5}
MAX_SCORE = sum(MAX_SCORES.values())
PERIOD_DAYS = {"twoWeeks": 14, "sixMonths": 182}
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
HEATMAP_WEEKS = 25  # the design shows Jun 8 to Nov 28: 24 full weeks plus the current one


def round_half_up(x: float) -> int:
    # Swift's .rounded() rounds 0.5 away from zero; Python's round() would round it to even.
    return int(x + 0.5)


def history_score(checklist: list[dict]) -> int:
    """Same as Scoring.historyScore in ios/CoStar/Models/Feedback.swift: round(asked / not skipped × 10)."""
    due = [c for c in checklist if c["status"] != "skipped"]
    if not due:
        return 0
    asked = sum(1 for c in due if c["status"] == "ok")
    return round_half_up(asked / len(due) * MAX_SCORES["history"])


def scores(feedback: dict) -> dict:
    out = {"history": history_score(feedback["checklist"])}
    for rating in feedback["communication"]:
        out[rating["category"]] = rating["score"]
    return out


def total(feedback: dict) -> int:
    return sum(scores(feedback).values())


# Demo history: reproduces ios/CoStar/Services/SampleData.swift, shared by every device.

DEMO_START = date(2026, 6, 8)
DEMO_DAILY_COUNTS = [
    0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 1, 2, 0, 0,
    2, 0, 0, 0, 1, 0, 1,
    0, 0, 2, 0, 0, 0, 0,
    0, 1, 0, 0, 0, 0, 0,
    0, 0, 1, 2, 0, 0, 0,
    0, 0, 0, 1, 0, 2, 0,
    0, 3, 3, 1, 0, 2, 0,
    1, 0, 2, 0, 2, 2, 3,
    0, 0, 0, 0, 0, 4, 0,
    0, 1, 2, 0, 0, 0, 1,
    1, 2, 1, 0, 1, 0, 2,
    2, 0, 0, 0, 0, 0, 1,
    1, 0, 1, 3, 0, 2, 0,
    0, 1, 2, 0, 3, 2, 0,
    0, 1, 0, 0, 2, 0, 0,
    0, 1, 0, 2, 1, 1, 2,
    0, 1, 0, 0, 0, 0, 0,
    1, 0, 1, 0, 0, 3, 1,
    0, 1, 2, 1, 0, 0, 0,
    0, 0, 3, 1, 0, 4, 2,
    2, 0, 1, 0, 3, 1, 0,
    0, 3, 0, 2, 0, 4, 1,
    2, 3, 4, 2, 1, 1, 0,
    1, 1, 2, 1, 3, 3,
]

DEMO_FEEDBACK = {
    "sessionID": "session-thomas-today",
    "checklist": [
        {"name": "Location", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Character", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Severity", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Since", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Trigger", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Radiation", "status": "missed", "finding": None, "studentAnswer": "“Forgot.”",
         "tip": "Arm or jaw pain points to angina."},
        {"name": "Why now", "status": "missed", "finding": None, "studentAnswer": None,
         "tip": "His wife made him come. Ask why."},
        {"name": "Conditions", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Medication", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Allergies", "status": "skipped", "finding": None, "studentAnswer": "“No drugs planned yet.”",
         "tip": "Fair. Ask before prescribing."},
        {"name": "Operations", "status": "skipped", "finding": None, "studentAnswer": "“Not relevant now.”",
         "tip": "Fair."},
        {"name": "Smoking", "status": "missed", "finding": "“A few times a week”", "studentAnswer": "“Took his word.”",
         "tip": "He downplays. Ask pack-years."},
        {"name": "Alcohol", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Exercise", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Breathing", "status": "missed", "finding": None, "studentAnswer": None,
         "tip": "Breathless on the stairs?"},
        {"name": "Sleep, weight", "status": "skipped", "finding": None, "studentAnswer": "“No time.”",
         "tip": "Fine. Weight loss if time allows."},
        {"name": "Family", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
        {"name": "Home", "status": "ok", "finding": None, "studentAnswer": None, "tip": None},
    ],
    "communication": [
        {"category": "empathy", "score": 3, "good": "Let him finish", "bad": "Missed “my wife made me come”",
         "quote": "Patient: “I wanted to be asked why.”"},
        {"category": "structure", "score": 4, "good": "Open, then closed questions", "bad": "No summary at the end",
         "quote": None},
        {"category": "verbal", "score": 4, "good": "Short, clear questions", "bad": "“Dyspnoea” not explained",
         "quote": None},
        {"category": "nonVerbal", "score": 3, "good": "Calm pace", "bad": "Interrupted twice", "quote": None},
    ],
    "summary": "Starting with open questions got Thomas talking. Next time, don't take his answers at face value: "
               "ask how much he smokes.",
    "strength": "Open questions first",
    "nextTime": "Ask how much he smokes",
    "changeSinceLast": 2,
    "sources": [
        {"area": "History", "basis": "AMBOSS history checklist"},
        {"area": "Communication", "basis": "OSCE global rating, Heidelberg"},
    ],
}

DEMO_CASE_ID = "thomas-58-chest-tightness"
DEMO_TRANSCRIPT = [{"id": i, "speaker": speaker, "seconds": seconds, "text": text} for i, speaker, seconds, text in [
    (1, "doctor", 2, "Hello, I'm the doctor today. What brings you in?"),
    (2, "patient", 6, "Just a bit tired lately."),
    (3, "doctor", 10, "Tell me more about that."),
    (4, "patient", 13, "Well, there's this tightness in my chest. On the stairs, mostly."),
    (5, "doctor", 20, "Where exactly do you feel it?"),
    (6, "patient", 23, "Here, in the middle."),
    (7, "doctor", 27, "How bad is it, from zero to ten?"),
    (8, "patient", 31, "Maybe a seven. It goes away when I stop."),
    (9, "doctor", 37, "Since when do you have it?"),
    (10, "patient", 40, "Two weeks or so. My wife says I should—"),
    (11, "doctor", 43, "Do you have any other conditions?"),
    (12, "patient", 47, "High blood pressure. I have tablets for it."),
    (13, "doctor", 52, "Do you take them every day?"),
    (14, "patient", 55, "Sometimes I forget."),
    (15, "doctor", 61, "Do you smoke?"),
    (16, "patient", 64, "A few times a week."),
    (17, "doctor", 68, "Okay. Any dyspnoea?"),
    (18, "patient", 72, "Any what?"),
    (19, "doctor", 75, "Sorry, let's move on. Does anyone in your family have heart problems?"),
    (20, "patient", 80, "My father had a heart attack."),
    (21, "doctor", 85, "Who do you live with?"),
    (22, "patient", 88, "With my wife. She made me come, actually."),
    (23, "doctor", 92, "Okay. Thank you, that's all for now."),
]]


def _demo_row(session_id, case_id, name, age, role, subtitle, highlighted, day, *points) -> dict:
    return {"id": session_id, "patientName": name, "patientAge": age, "role": role,
            "portraitPath": f"/static/personas/{case_id}-home-palette.jpg",
            "subtitle": subtitle, "isSubtitleHighlighted": highlighted, "date": day,
            "scores": dict(zip(CATEGORIES, points))}


DEMO_SESSIONS = [  # newest first; only Thomas has feedback, the others are invented rows with category scores
    {"id": "session-thomas-today", "patientName": "Thomas", "patientAge": 58, "role": "doctor",
     "portraitPath": "/static/personas/thomas-58-chest-tightness-home-palette.jpg",
     "subtitle": "Chest tightness", "isSubtitleHighlighted": False, "date": date(2026, 11, 28),
     "scores": scores(DEMO_FEEDBACK)},
    _demo_row("session-emily-nov26", "s3-flank-pain-emily", "Emily Clarke", 19, "doctor",
              "Flank pain", False, date(2026, 11, 26), 7, 4, 3, 3, 3),
    _demo_row("session-claudia-nov24", "s2-breathlessness-claudia", "Claudia Seidl", 37, "patient",
              "Partner missed: past clots", True, date(2026, 11, 24), 7, 3, 3, 3, 3),
    _demo_row("session-daniel-nov20", "s4-abdominal-pain-daniel", "Daniel Shaw", 33, "doctor",
              "Abdominal pain", False, date(2026, 11, 20), 6, 2, 4, 3, 3),
    _demo_row("session-ryan-nov17", "s1-chest-pain-ryan", "Ryan Doyle", 20, "doctor",
              "Burning chest pain", False, date(2026, 11, 17), 5, 3, 3, 3, 3),
    _demo_row("session-margaret-nov12", "s5-headache-margaret", "Margaret Hayes", 63, "doctor",
              "Sudden headache", False, date(2026, 11, 12), 5, 2, 3, 3, 2),
]


def _deltas(pairs: dict) -> list[dict]:
    return [{"category": c, "from": pairs[c][0], "to": pairs[c][1], "max": MAX_SCORES[c]} for c in CATEGORIES]


DEMO_PERIODS = [
    {"kind": "twoWeeks", "deltas": _deltas({"history": (6, 7), "empathy": (1, 3), "structure": (3, 4),
                                            "verbal": (3, 4), "nonVerbal": (3, 3)})},
    {"kind": "sixMonths", "deltas": _deltas({"history": (5, 7), "empathy": (1, 3), "structure": (3, 4),
                                             "verbal": (3, 4), "nonVerbal": (2, 3)})},
]


def demo_feedback(session_id: str) -> dict | None:
    return DEMO_FEEDBACK if config.demo_history() and session_id == DEMO_FEEDBACK["sessionID"] else None


# Merged history

def _case_public(case_id: str) -> dict:
    try:
        from app.cases import get_case  # voice's package; imported late so core runs without it
        return get_case(case_id).public
    except (ImportError, KeyError):
        log.warning("case %s not found for the session list", case_id)
        return {}


def _subtitle(role: str, feedback: dict, case: dict) -> tuple[str, bool]:
    if role == "patient":
        missed = [c["name"] for c in feedback["checklist"] if c["status"] == "missed"]
        if missed:
            return f"Partner missed: {missed[0].lower()}", True
    return case.get("chiefComplaint", ""), False


def sessions(device: str) -> list[dict]:
    """Real finished sessions of the device (newest first), then the demo history. Internal shape with date and scores."""
    out = []
    for row in store.finished_sessions(device):
        session, role, feedback = row["session"], row["role"], row["feedback"]
        case = _case_public(session.case_id)
        subtitle, highlighted = _subtitle(role, feedback, case)
        session_scores = scores(feedback)
        out.append({"id": session.id, "patientName": case.get("name", "Patient"), "patientAge": case.get("age", 0),
                    "portraitPath": case.get("portraitPath"), "role": role, "subtitle": subtitle, "isSubtitleHighlighted": highlighted,
                    "date": datetime.fromisoformat(session.finished_at).astimezone().date(),
                    "scores": session_scores, "demo": False})
    if config.demo_history():
        out += [{**s, "demo": True} for s in DEMO_SESSIONS]
    return out


def date_label(day: date, role: str, today: date) -> str:
    age = (today - day).days
    if age == 0:
        label = "Today"
    elif 0 < age <= 6:
        label = WEEKDAYS[day.weekday()]
    else:
        label = f"{MONTHS[day.month - 1]} {day.day}"
    return f"Partner · {label}" if role == "patient" else label


def session_summaries(device: str, today: date | None = None) -> list[dict]:
    today = today or date.today()
    return [{"id": s["id"], "patientName": s["patientName"], "patientAge": s["patientAge"],
             "portraitPath": s.get("portraitPath"), "role": s["role"], "subtitle": s["subtitle"], "isSubtitleHighlighted": s["isSubtitleHighlighted"],
             "points": sum(s["scores"].values()), "dateLabel": date_label(s["date"], s["role"], today)}
            for s in sessions(device)]


def latest_points(device: str) -> int | None:
    """Points of the device's newest finished session (demo included), for changeSinceLast."""
    items = sessions(device)
    return sum(items[0]["scores"].values()) if items else None


def _period(kind: str, items: list[dict], today: date) -> dict:
    days = PERIOD_DAYS[kind]
    start = today - timedelta(days=days - 1)
    in_period = [s for s in items if start <= s["date"] <= today]
    latest = items[0]["scores"] if items else {c: 0 for c in CATEGORIES}
    first_third = [s for s in in_period if s["date"] < start + timedelta(days=days // 3)] or in_period[-1:]
    pairs = {}
    for c in CATEGORIES:
        before = (round_half_up(sum(s["scores"][c] for s in first_third) / len(first_third))
                  if first_third else latest[c])
        pairs[c] = (before, latest[c])
    return {"kind": kind, "deltas": _deltas(pairs)}


def overview(device: str, today: date | None = None) -> dict:
    today = today or date.today()
    items = sessions(device)
    real = [s for s in items if not s["demo"]]

    counts = Counter(s["date"] for s in real)
    if config.demo_history():
        for offset, n in enumerate(DEMO_DAILY_COUNTS):
            counts[DEMO_START + timedelta(days=offset)] += n
    first_day = today - timedelta(days=today.weekday(), weeks=HEATMAP_WEEKS - 1)
    daily = [first_day + timedelta(days=i) for i in range((today - first_day).days + 1)]

    streak, day = 0, today if counts[today] else today - timedelta(days=1)
    while counts[day]:
        streak, day = streak + 1, day - timedelta(days=1)

    if real or not config.demo_history():
        periods = [_period(kind, items, today) for kind in PERIOD_DAYS]
    else:
        periods = DEMO_PERIODS

    return {
        "lastScore": sum(items[0]["scores"].values()) if items else 0,
        "maxScore": MAX_SCORE,
        "streakDays": streak,
        "periods": periods,
        "dailyPractice": [{"date": d.isoformat(), "sessions": counts[d]} for d in daily],
    }
