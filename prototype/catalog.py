"""Catalog of anticipated doctor questions with prepared patient cues and cached Aura-2 audio, plus a fast classifier."""

from __future__ import annotations

import array
import asyncio
import hashlib
import os
import ssl
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

import httpx2  # comes with the openai and anthropic SDKs
import openai

MODEL = "gpt-6-luna"
CONFIDENCE_MIN = 0.6          # see the self-check numbers in the report
CONTEXT_TURNS = 4             # earlier turns shown to the classifier
OTHER = "other_question"
NOT_QUESTION = "not_a_question"

HERE = Path(__file__).resolve().parent
AUDIO_DIR = HERE / "audio_cache"
TTS_URL = "https://api.deepgram.com/v1/speak"
TTS_PARALLEL = 4              # stays well below Deepgram's concurrency limit
TTS_SPEED = os.getenv("DEEPGRAM_TTS_SPEED", "1.15")  # a bit faster than normal: the doctor is waiting

try:
    import truststore  # python.org builds ship no CA file, same as server.py
    SSL_CTX = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
except ImportError:
    SSL_CTX = ssl.create_default_context()


@dataclass(frozen=True)
class Entry:
    id: str
    description: str      # for the classifier
    show: str             # screen text: 1 to 3 short lines, "Label: value" where there are several facts, digits not number words
    say: str              # spoken key words for the earbud, 2 to 5 words, as short as possible
    in_briefing: bool     # True: the fact is in the briefing (screen only unless "speak briefing hints" is on)


E = Entry
B, NEW = True, False  # in the briefing / invented here
CATALOG: list[Entry] = [
    # In the briefing: shown on screen so the actor need not search the briefing.
    E("reason_for_visit", "Doctor asks why the patient came in today, what the problem is, or how they can help.",
      "Chest pain\nWife made me come", "Chest pain, wife insisted", B),
    E("describe_pain", "Doctor asks an open question about the pain: describe it, tell me more about it.",
      "What: heavy pressure\nWhere: middle of chest\nSince: 3 days", "Heavy pressure, three days", B),
    E("pain_location", "Doctor asks where exactly the pain is.", "Middle of chest\nBehind breastbone", "Middle, behind breastbone", B),
    E("onset", "Doctor asks when the pain started: how many days or hours ago.",
      "Started: 3 days ago\nWorst: today, 7 am", "Three days ago", B),
    E("onset_activity", "Doctor asks what the patient was doing when the pain started or came on.",
      "First time: shopping up the stairs\nToday: walking to the car, cold", "Stairs, carrying shopping", B),
    E("frequency", "Doctor asks how often the pain comes, whether it happened before, or whether this is the first time.",
      "How often: 4-5 times in 3 days\nBefore that: never", "Four or five times", B),
    E("episode_duration", "Doctor asks how long one attack or episode of the pain lasts.",
      "Usually: 5 min\nThis morning: 20 min", "Five minutes, today twenty", B),
    E("pain_now", "Doctor asks whether the patient has the pain right now, at this moment.",
      "Now: yes, dull, 2/10", "Yes, dull, two", B),
    E("pain_character", "Doctor asks what the pain feels like: pressure, sharp, burning, stabbing.",
      "Heavy pressure, not sharp\n\"Someone sitting on my chest\"", "Heavy pressure, not sharp", B),
    E("severity", "Doctor asks how bad or strong the pain is, e.g. on a scale from 0 to 10.",
      "Morning: 7/10\nNow: 2/10", "Seven, now two", B),
    E("radiation", "Doctor asks whether the pain spreads or moves anywhere else (arm, jaw, back).",
      "Left arm and jaw", "Left arm and jaw", B),
    E("worse_better", "Doctor asks what makes the pain worse or better, or what the patient does to ease it.",
      "Worse: walking, stairs, cold air\nBetter: sitting, rest", "Worse walking, rest helps", B),
    E("breathing_pressing", "Doctor asks whether breathing in, coughing, turning the body or pressing on the chest changes the pain.",
      "Breathing: no change\nPressing: no change", "No change", B),
    E("accompanying_symptoms", "Doctor asks about other symptoms with the pain, like sweating or shortness of breath.",
      "Sweaty: this morning\nShort of breath: a bit", "Sweaty, bit breathless", B),
    E("occupation", "Doctor asks about the patient's job or work.", "Van driver, 25 years\nLots of lifting", "Van driver", B),
    E("living_situation", "Doctor asks who the patient lives with or who supports them at home.",
      "Wife: Linda\nSon: Tom, 22", "Wife Linda, son Tom", B),
    E("smoking", "Doctor asks whether the patient smokes or used to smoke.", "20 a day since 18\nTried to stop twice", "Twenty a day", B),
    E("alcohol", "Doctor asks whether or how much alcohol the patient drinks.", "3-4 pints, weekends", "Few pints, weekends", B),
    E("name_age", "Doctor asks the patient's name or age.", "Robert Miller, \"Rob\"\nAge: 58", "Rob Miller, fifty-eight", B),
    E("concerns", "Doctor asks what worries or frightens the patient most about this, or what they are afraid of.",
      "Missing work\nDeep down: the heart", "Missing work, the heart", B),
    # Not in the briefing: invented, all consistent (one condition: high blood pressure, one tablet; smoker; no operations).
    E("date_of_birth", "Doctor asks for the date of birth (also when asked together with the name).",
      "14 March 1968", "Fourteenth March, sixty-eight", NEW),
    E("arrival_company", "Doctor asks how the patient got to the hospital, who brought them, or who is with them today.",
      "Linda drove me\nShe's in the waiting room", "Linda drove, she's waiting", NEW),
    E("allergies", "Doctor asks about allergies or intolerances to medicines or anything else.", "None known", "None known", NEW),
    E("medication", "Doctor asks what medicines or tablets the patient takes regularly.",
      "Blood pressure: 1 tablet a day\nNothing else", "Blood pressure tablet", NEW),
    E("pain_medicine", "Doctor asks whether the patient took any medicine or painkiller for this pain.",
      "Nothing, just rested", "Nothing, just rested", NEW),
    E("past_illnesses", "Doctor asks about illnesses or conditions, past or ongoing, e.g. high blood pressure, cholesterol, "
      "diabetes, heart or lung disease.", "Blood pressure: high, on a tablet\nCholesterol: don't know\nDiabetes: no",
      "High blood pressure only", NEW),
    E("heart_tests", "Doctor asks whether the patient had heart tests before, e.g. an ECG, stress test or heart scan.",
      "ECG: once, years ago, normal\nNothing else", "One ECG, years ago, fine", NEW),
    E("operations_hospital", "Doctor asks about previous operations or hospital stays.",
      "Operations: none\nHospital stays: none", "No, never", NEW),
    E("family_history", "Doctor asks about illnesses in the family, e.g. heart disease in parents or siblings.",
      "Dad: heart attack at 60", "Dad, heart attack at sixty", NEW),
    E("own_idea_cause", "Doctor asks what the patient thinks is causing the pain.", "Pulled muscle, maybe", "Pulled muscle, maybe", NEW),
    E("last_meal", "Doctor asks when the patient last ate or drank, or what.", "Toast and tea, 6 am", "Toast, six o'clock", NEW),
    E("nausea_dizziness", "Doctor asks about nausea, vomiting, dizziness or fainting.",
      "Nausea: no\nDizzy or fainting: no", "No, neither", NEW),
    E("palpitations", "Doctor asks about palpitations: the heart racing, pounding, fluttering or skipping beats.",
      "No racing heart", "No, never noticed", NEW),
    E("breathless_lying", "Doctor asks about breathlessness when lying flat or waking at night short of breath, or how many pillows.",
      "Lying flat: fine\nAt night: fine, 1 pillow", "No, fine lying flat", NEW),
    E("leg_swelling", "Doctor asks about swollen ankles or legs, or pain in the calves.", "No swollen legs", "No swelling", NEW),
    E("heartburn_meals", "Doctor asks about heartburn, indigestion or acid, or whether the pain is linked to meals.",
      "Heartburn: no\nAfter meals: no link", "No, not with food", NEW),
    E("cough", "Doctor asks about cough, phlegm or long-standing breathing problems (not breathlessness with this pain).",
      "Smoker's cough, mornings", "Smoker's cough, mornings", NEW),
    E("sleep", "Doctor asks how the patient sleeps.", "Sleep: fine\nNo pain at night", "Fine, no pain at night", NEW),
    E("weight_height", "Doctor asks the patient's current weight or height.", "Weight: 95 kg\nHeight: 178 cm",
      "Ninety-five kilos, one seventy-eight", NEW),
    E("general_symptoms", "Doctor asks about appetite, recent weight loss or gain, fever or night sweats.",
      "Appetite: fine\nWeight: stable\nFever: no", "Appetite fine, no fever", NEW),
    E("bowels_urine", "Doctor asks about bowel movements, stool, or passing urine.", "Bowels: normal\nWater: normal", "All normal", NEW),
    E("exercise_tolerance", "Doctor asks how fit the patient was, or how far they could walk or climb, before this started.",
      "Fine until this week", "Fine until this week", NEW),
    E("activity_diet", "Doctor asks about sport, regular exercise or what the patient usually eats.",
      "Sport: none\nFood: lots of takeaways", "No sport, takeaways", NEW),
    E("caffeine", "Doctor asks about coffee, tea, energy drinks or caffeine.", "Coffee: 4 cups a day", "Four coffees a day", NEW),
    E("recreational_drugs", "Doctor asks about recreational or illegal drugs.", "Drugs: never", "No, never", NEW),
    E("stress", "Doctor asks about stress at work or at home.", "Work: busy, long days\nHome: fine", "Busy at work", NEW),
    E("mood", "Doctor asks about the patient's mood, or feeling low, down or depressed.",
      "Mood: fine\nA bit worried now", "Fine, bit worried now", NEW),
    E("travel_contacts", "Doctor asks about recent travel, long journeys, or contact with sick people.",
      "Travel: none\nSick contacts: none", "No, nothing", NEW),
    E("family_doctor", "Doctor asks about the patient's family doctor or GP, or the last check-up.",
      "GP: Dr Hughes\nLast check-up: in spring", "Doctor Hughes", NEW),
    E("vaccinations", "Doctor asks about vaccinations or jabs, e.g. flu or COVID.",
      "Flu jab: every year\nOthers: up to date", "Up to date", NEW),
]
BY_ID = {e.id: e for e in CATALOG}
# Topic name plus spoken cue, so the Haiku fallback reads them as facts.
PREPARED_FACTS: list[str] = [f"{e.id.replace('_', ' ')}: {e.say}" for e in CATALOG if not e.in_briefing]


@dataclass
class Match:
    entry: Entry | None
    choice: str
    confidence: float


CONTEXT = """Two medical students role-play a consultation in English: one is the doctor, the other plays the patient Rob Miller, 58, who came in with chest pain. One microphone hears both, and speech recognition cuts the speech into turns without saying who spoke. Earlier turns carry a role label that is usually right. You judge only the NEWEST turn.

Doctors greet, ask, explain and give instructions. Patients answer and talk about their pain and their life in the first person ("I", "my"). A first-person statement such as "I take a tablet for my blood pressure" or "My dad had a heart attack" is the PATIENT answering, even though it names a topic the doctor might ask about. The microphone sometimes splits one sentence into two turns. If the previous turn was already a complete question, with or without a question mark ("Does this happen often?", "Any trouble with your stomach"), and the newest turn only adds a few words to it ("or is it the first?", "lately?"), the newest turn is not a new question. If the previous turn broke off before its topic was clear ("And what about your", "Have you ever had"), the newest turn finishes that question: judge the whole question."""

INSTRUCTIONS = f"""What is the newest turn? Choose a topic only if the newest turn is the doctor asking the patient for that information, in any wording, including short spoken forms like "any meds?". A doctor who repeats or rephrases an earlier question still counts. Choose "{OTHER}" when the doctor asks the patient something none of the topics covers. Choose "{NOT_QUESTION}" for everything else: greetings, explanations, instructions, small talk, any patient turn, and words that only extend a doctor question that was already complete in the previous turn."""

CHOICES = [{"value": e.id, "description": e.description} for e in CATALOG] + [
    {"value": OTHER, "description": "The doctor asks the patient something that is not in this list."},
    {"value": NOT_QUESTION, "description": "Not a question to the patient: greeting, statement, explanation, "
                                           "instruction, the patient speaking, or the tail of a doctor question that was already complete."},
]


def _transcript(turns: list[dict]) -> str:
    earlier = "\n".join(f"{t.get('role') or 'unknown'}: {t['text']}" for t in turns[:-1][-CONTEXT_TURNS:])
    return (f"Earlier turns:\n{earlier or '(none, this is the first turn)'}\n\n"
            f"NEWEST turn (speaker unknown):\n{turns[-1]['text']}")


async def classify(client: openai.AsyncOpenAI, turns: list[dict]) -> Match:
    res = await client.decisions.create(
        model=MODEL,
        input=[{"role": "developer", "content": CONTEXT}, {"role": "user", "content": _transcript(turns)}],
        questions=[{"type": "choice", "name": "turn", "instructions": INSTRUCTIONS, "choices": CHOICES}],
    )
    ans = res.answers[0]
    if ans.type != "choice":
        return Match(entry=None, choice=ans.type, confidence=0.0)  # refusal: let Haiku decide
    entry = BY_ID.get(str(ans.choice))
    if entry is not None and ans.confidence < CONFIDENCE_MIN:
        entry = None
    return Match(entry=entry, choice=str(ans.choice), confidence=ans.confidence)


# ---- prepared audio ----

def _cache_file(model: str, text: str) -> Path:
    return AUDIO_DIR / f"{hashlib.sha256(f'{model}|{TTS_SPEED}|{text}'.encode()).hexdigest()[:16]}.pcm"


async def _tts(http: httpx2.AsyncClient, key: str, model: str, text: str) -> bytes:
    params = {"model": model, "encoding": "linear16", "sample_rate": 24000, "container": "none", "speed": TTS_SPEED}  # raw s16le mono
    for attempt in range(4):
        r = await http.post(TTS_URL, params=params, json={"text": text}, headers={"Authorization": f"Token {key}"})
        if r.status_code != 429:
            r.raise_for_status()
            return r.content
        await asyncio.sleep(1 + attempt * 2)  # rate limited: back off and retry
    r.raise_for_status()
    return r.content


def _trim_start(pcm: bytes, keep_ms: int = 10) -> bytes:
    """Cut the silence before the first word (measured: up to 400 ms per clip)."""
    samples = array.array("h", pcm[:len(pcm) // 2 * 2])
    first = next((i for i, v in enumerate(samples) if abs(v) > 400), 0)
    return samples[max(0, first - keep_ms * 24):].tobytes()


async def load_audio(deepgram_key: str) -> dict[str, bytes]:
    model = os.getenv("DEEPGRAM_TTS_MODEL", "aura-2-thalia-en")
    AUDIO_DIR.mkdir(exist_ok=True)
    sem = asyncio.Semaphore(TTS_PARALLEL)

    async def one(http, e: Entry) -> tuple[str, bytes]:
        path = _cache_file(model, e.say)
        if path.exists():
            return e.id, _trim_start(path.read_bytes())
        async with sem:
            pcm = await _tts(http, deepgram_key, model, e.say)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(pcm)
        tmp.replace(path)  # never leave a half-written clip in the cache
        return e.id, _trim_start(pcm)

    async with httpx2.AsyncClient(verify=SSL_CTX, timeout=30) as http:
        pairs = await asyncio.gather(*(one(http, e) for e in CATALOG))  # all entries: the toggle can speak briefing hints too
    return dict(pairs)


# ---- self-check: python catalog.py ----

D, P = "doctor", "patient"
OPEN = [(D, "Hello, I'm Doctor Smith. What brings you in today?"),
        (P, "Chest pain. My wife made me come. Probably nothing.")]
# (earlier turns, newest turn, expected value)
SCRIPT = [
    ([], "Good morning, I'm Doctor Smith, one of the doctors here.", NOT_QUESTION),
    ([(D, "Good morning, I'm Doctor Smith.")], "What brings you in today?", "reason_for_visit"),
    # the pain
    (OPEN, "Can you describe the pain a bit more closely?", "describe_pain"),
    (OPEN, "Okay. Where exactly is the pain?", "pain_location"),
    (OPEN, "When did it start?", "onset"),
    (OPEN, "What were you doing when it first came on?", "onset_activity"),
    (OPEN, "Have you ever had this pain before?", "frequency"),
    (OPEN, "Did you have this kind of pain more often, or is it already now?", "frequency"),  # live, garbled
    (OPEN, "How long does it last when it comes?", "episode_duration"),
    (OPEN, "Do you have the pain right now?", "pain_now"),
    (OPEN, "How would you describe it, is it sharp or more like pressure?", "pain_character"),
    (OPEN, "On a scale from one to ten, how bad is it?", "severity"),
    (OPEN, "Does it go anywhere else, like your arm?", "radiation"),
    (OPEN, "What makes it worse?", "worse_better"),
    (OPEN, "Does it hurt more when you breathe in?", "breathing_pressing"),
    (OPEN, "Does it hurt when you press on your chest?", "breathing_pressing"),
    (OPEN, "Anything else with the pain, like sweating?", "accompanying_symptoms"),
    (OPEN, "What worries you most about this?", "concerns"),
    (OPEN, "What do you think it is?", "own_idea_cause"),
    # live test: these went to Haiku or the wrong entry
    (OPEN + [(D, "Can you describe the pain a bit more closely?"), (P, "Heavy pressure in the middle of my chest, for three days now.")],
     "For three days. So, um, does this happen often, this kind of pain?", "frequency"),
    (OPEN + [(P, "Heavy pressure in the middle of my chest, for three days now."),
             (D, "For three days. So, um, does this happen often, this kind of pain?")], "or is it the first?", NOT_QUESTION),
    ([(D, "Where exactly do you feel the pain"), (P, "In the middle of my chest.")], "do you sleep well", "sleep"),
    ([(D, "do you sleep well"), (P, "Not great. I wake up a lot.")], "Why is that?", OTHER),
    # heart and general history
    (OPEN, "Do you ever feel your heart racing or skipping a beat?", "palpitations"),
    (OPEN, "Do you get short of breath when you lie flat at night?", "breathless_lying"),
    (OPEN, "Any swelling in your ankles?", "leg_swelling"),
    (OPEN, "Do you get heartburn, or is it worse after eating?", "heartburn_meals"),
    (OPEN, "Any cough?", "cough"),
    (OPEN, "Have you been feeling sick at all, or dizzy?", "nausea_dizziness"),
    (OPEN, "Do you have high blood pressure, cholesterol or diabetes?", "past_illnesses"),
    (OPEN, "Do you have any illnesses, like high blood pressure or diabetes?", "past_illnesses"),
    (OPEN, "Have you ever had an ECG or any heart tests before?", "heart_tests"),
    (OPEN, "Have you ever had an operation or been in hospital?", "operations_hospital"),
    (OPEN, "Do you take medication?", "medication"),
    (OPEN, "any meds", "medication"),
    (OPEN, "Are you on any tablets at the moment, anything regular?", "medication"),
    (OPEN, "Did you take anything for the pain?", "pain_medicine"),
    (OPEN, "Any allergies?", "allergies"),
    (OPEN, "Does anyone in your family have heart problems?", "family_history"),
    (OPEN, "So what about your parents, are they healthy?", "family_history"),
    (OPEN, "Before this week, how far could you walk without stopping?", "exercise_tolerance"),
    (OPEN, "Any fever or weight loss recently?", "general_symptoms"),
    (OPEN, "How much do you weigh, roughly?", "weight_height"),
    (OPEN, "Any problems with your bowels or passing water?", "bowels_urine"),
    (OPEN, "When did you last eat something?", "last_meal"),
    (OPEN, "Have you travelled anywhere recently?", "travel_contacts"),
    (OPEN, "Are your vaccinations up to date?", "vaccinations"),
    (OPEN, "Who is your family doctor?", "family_doctor"),
    # person and lifestyle
    (OPEN, "Can you tell me your full name and date of birth?", "date_of_birth"),
    (OPEN, "And how old are you?", "name_age"),
    (OPEN, "How did you get here today?", "arrival_company"),
    (OPEN, "Who drove you to the hospital today?", "arrival_company"),
    (OPEN, "What do you do for a living?", "occupation"),
    (OPEN, "Who do you live with?", "living_situation"),
    (OPEN, "Do you smoke?", "smoking"),
    (OPEN, "Do you drink alcohol?", "alcohol"),
    (OPEN, "Do you drink much coffee?", "caffeine"),
    (OPEN, "Do you use any recreational drugs?", "recreational_drugs"),
    (OPEN, "Do you do any sport?", "activity_diet"),
    (OPEN, "Are you under a lot of stress at the moment?", "stress"),
    (OPEN, "How has your mood been lately?", "mood"),
    # not in the catalog: Haiku
    (OPEN, "Do you have any pets?", OTHER),
    (OPEN, "What are your hobbies?", OTHER),
    (OPEN + [(D, "Do you take medication?"), (P, "Blood pressure tablet.")], "For how long?", OTHER),
    # not a question: doctor statements
    (OPEN, "Okay, I'm going to listen to your chest now.", NOT_QUESTION),
    (OPEN, "Thank you. We'll do an ECG and some blood tests to check your heart.", NOT_QUESTION),
    # patient answers that name a topic
    (OPEN + [(D, "Do you take any medication?")], "I take a tablet for my blood pressure, every morning.", NOT_QUESTION),
    (OPEN + [(D, "Any heart problems in the family?")], "My dad had a heart attack when he was sixty.", NOT_QUESTION),
    (OPEN + [(D, "Do you drink alcohol?")], "A few pints at the weekend, that's all.", NOT_QUESTION),
    (OPEN + [(D, "Any allergies?")], "No allergies that I know of.", NOT_QUESTION),
    (OPEN + [(D, "Does this happen often?")], "Four or five times since Tuesday, always on the stairs.", NOT_QUESTION),
    (OPEN + [(D, "Do you sleep well?")], "Yes, I sleep fine, the pain never wakes me.", NOT_QUESTION),
    (OPEN + [(D, "How much do you weigh?")], "About ninety-five kilos, and I'm one seventy-eight.", NOT_QUESTION),
    (OPEN + [(D, "Any palpitations?")], "No, my heart doesn't race or anything.", NOT_QUESTION),
    (OPEN + [(D, "Do you drink coffee?")], "Four cups a day, I need it for the driving.", NOT_QUESTION),
    (OPEN + [(D, "What worries you most?")], "That it's my heart. And I can't miss work.", NOT_QUESTION),
    (OPEN + [(D, "Is there anything you want to ask me?")], "Is it my heart, doctor?", NOT_QUESTION),
    # split questions
    (OPEN + [(D, "Do you have any past illnesses")], "in the last years?", NOT_QUESTION),
    (OPEN + [(D, "And what about your")], "family, any heart problems?", "family_history"),
    (OPEN + [(D, "Have you ever had")], "an ECG before?", "heart_tests"),
    (OPEN + [(D, "How long does the pain")], "usually last?", "episode_duration"),
    (OPEN + [(D, "Do you take any medication?"), (P, "Blood pressure tablet in the morning."), (D, "Any allergies?")],
     "Sorry, which tablet did you say you take?", "medication"),
]


async def _self_check() -> None:
    from dotenv import dotenv_values
    env = dotenv_values(HERE / ".env")
    t = time.perf_counter()
    clips = await load_audio(env.get("DEEPGRAM_API_KEY") or os.getenv("DEEPGRAM_API_KEY", ""))
    gen_s = time.perf_counter() - t
    total = sum(len(b) for b in clips.values())
    print(f"audio: {len(clips)} clips, {total / 48000:.1f} s, {total / 1024:.0f} KiB, load took {gen_s:.1f} s")
    print(f"catalog: {len(CATALOG)} entries, {sum(e.in_briefing for e in CATALOG)} in the briefing")
    for e in CATALOG:  # the page and the earbud rely on these limits
        if not 1 <= len(e.show.splitlines()) <= 3 or not 1 <= len(e.say.split()) <= 5:
            print(f"  check text length of {e.id}: show {e.show!r}, say {e.say!r}")
    untested = sorted(set(BY_ID) - {exp for _, _, exp in SCRIPT})
    print(f"entries without a self-check case: {untested or 'none'}")

    client = openai.AsyncOpenAI(api_key=env.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY"))
    print(f"\n{'ok':3} {'expected':22} {'chosen':22} {'conf':>5} {'ms':>5}  turn")
    ms_all, ok, patient_hits = [], 0, 0
    for earlier, text, expected in SCRIPT:
        turns = [{"index": i, "role": r, "text": x} for i, (r, x) in enumerate(earlier)]
        turns.append({"index": len(turns), "role": None, "text": text})
        t = time.perf_counter()
        m = await classify(client, turns)
        ms = (time.perf_counter() - t) * 1000
        ms_all.append(ms)
        got = m.entry.id if m.entry else None
        good = got == expected if expected in BY_ID else got is None  # both catch-alls mean "Haiku path"
        ok += good
        patient_hits += expected == NOT_QUESTION and got is not None
        mark = "" if m.entry or m.choice not in BY_ID else " (below threshold)"
        print(f"{'ok' if good else 'XX':3} {expected:22} {m.choice:22} {m.confidence:5.2f} {ms:5.0f}  {text}{mark}")
    warm = sorted(ms_all[1:])
    print(f"\naccuracy {ok}/{len(SCRIPT)}; non-questions that hit the catalog: {patient_hits}")
    print(f"latency ms: cold (first call) {ms_all[0]:.0f}; warm median {statistics.median(warm):.0f}, "
          f"p90 {warm[int(0.9 * (len(warm) - 1))]:.0f}, max {warm[-1]:.0f}")


if __name__ == "__main__":
    asyncio.run(_self_check())
