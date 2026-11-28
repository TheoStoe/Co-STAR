"""Fast classifier of doctor questions against the case catalog, and the cached Aura-2 audio of the cues.

Self-check: backend/.venv/bin/python -m app.voice.catalog
"""
from __future__ import annotations

import array
import asyncio
import hashlib
import statistics
import time
from dataclasses import dataclass

import httpx2  # comes with the openai and anthropic SDKs
import openai

from app.cases import Case, Entry, get_case, DEFAULT_CASE_ID
from app.voice.common import AUDIO_DIR, SSL_CTX, key, setting

MODEL = "gpt-6-luna"
CONFIDENCE_MIN = 0.6          # tuned in the prototype's live tests
CONTEXT_TURNS = 4             # earlier turns shown to the classifier
OTHER = "other_question"
NOT_QUESTION = "not_a_question"

TTS_URL = "https://api.deepgram.com/v1/speak"
TTS_PARALLEL = 4              # stays well below Deepgram's concurrency limit
TTS_SPEED = setting("DEEPGRAM_TTS_SPEED", "1.15")  # a bit faster than normal: the doctor is waiting
TTS_MODEL = setting("DEEPGRAM_TTS_MODEL", "aura-2-thalia-en")  # cue voice in the earbud


@dataclass
class Match:
    entry: Entry | None
    choice: str
    confidence: float


CONTEXT = """Two medical students role-play a consultation in English: one is the doctor, the other plays the patient {situation}. One microphone hears both, and speech recognition cuts the speech into turns without saying who spoke. Earlier turns carry a role label that is usually right. You judge only the NEWEST turn.

Doctors greet, ask, explain and give instructions. Patients answer and talk about their pain and their life in the first person ("I", "my"). A first-person statement such as "I take a tablet for my blood pressure" or "My dad had a heart attack" is the PATIENT answering, even though it names a topic the doctor might ask about. The microphone sometimes splits one sentence into two turns. If the previous turn was already a complete question, with or without a question mark ("Does this happen often?", "Any trouble with your stomach"), and the newest turn only adds a few words to it ("or is it the first?", "lately?"), the newest turn is not a new question. If the previous turn broke off before its topic was clear ("And what about your", "Have you ever had"), the newest turn finishes that question: judge the whole question."""

INSTRUCTIONS = f"""What is the newest turn? Choose a topic only if the newest turn is the doctor asking the patient for that information, in any wording, including short spoken forms like "any meds?". A doctor who repeats or rephrases an earlier question still counts. Choose "{OTHER}" when the doctor asks the patient something none of the topics covers. Choose "{NOT_QUESTION}" for everything else: greetings, explanations, instructions, small talk, any patient turn, and words that only extend a doctor question that was already complete in the previous turn."""


def _choices(case: Case) -> list[dict]:
    return [{"value": e.id, "description": e.description} for e in case.catalog] + [
        {"value": OTHER, "description": "The doctor asks the patient something that is not in this list."},
        {"value": NOT_QUESTION, "description": "Not a question to the patient: greeting, statement, explanation, "
                                               "instruction, the patient speaking, or the tail of a doctor question that was already complete."},
    ]


def _transcript(turns: list[dict]) -> str:
    earlier = "\n".join(f"{t.get('role') or 'unknown'}: {t['text']}" for t in turns[:-1][-CONTEXT_TURNS:])
    return (f"Earlier turns:\n{earlier or '(none, this is the first turn)'}\n\n"
            f"NEWEST turn (speaker unknown):\n{turns[-1]['text']}")


async def classify(client: openai.AsyncOpenAI, case: Case, turns: list[dict]) -> Match:
    res = await client.decisions.create(
        model=MODEL,
        input=[{"role": "developer", "content": CONTEXT.format(situation=case.situation)},
               {"role": "user", "content": _transcript(turns)}],
        questions=[{"type": "choice", "name": "turn", "instructions": INSTRUCTIONS, "choices": _choices(case)}],
    )
    ans = res.answers[0]
    if ans.type != "choice":
        return Match(entry=None, choice=ans.type, confidence=0.0)  # refusal: let the LLM decide
    entry = next((e for e in case.catalog if e.id == str(ans.choice)), None)
    if entry is not None and ans.confidence < CONFIDENCE_MIN:
        entry = None
    return Match(entry=entry, choice=str(ans.choice), confidence=ans.confidence)


# ---- prepared audio ----

def _cache_file(model: str, text: str):
    return AUDIO_DIR / f"{hashlib.sha256(f'{model}|{TTS_SPEED}|{text}'.encode()).hexdigest()[:16]}.pcm"


async def _tts(http: httpx2.AsyncClient, deepgram_key: str, model: str, text: str) -> bytes:
    params = {"model": model, "encoding": "linear16", "sample_rate": 24000, "container": "none", "speed": TTS_SPEED}  # raw s16le mono
    for attempt in range(4):
        r = await http.post(TTS_URL, params=params, json={"text": text}, headers={"Authorization": f"Token {deepgram_key}"})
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


async def load_audio(deepgram_key: str, case: Case) -> dict[str, bytes]:
    model = TTS_MODEL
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
        pairs = await asyncio.gather(*(one(http, e) for e in case.catalog))
    return dict(pairs)


# ---- self-check ----

D, P = "doctor", "patient"
OPEN = [(D, "Hello, I'm Doctor Smith. What brings you in today?"),
        (P, "Just a bit tired lately. My wife made me come. Probably nothing.")]
# (earlier turns, newest turn, expected value)
SCRIPT = [
    ([], "Good morning, I'm Doctor Smith, one of the doctors here.", NOT_QUESTION),
    ([(D, "Good morning, I'm Doctor Smith.")], "What brings you in today?", "reason_for_visit"),
    (OPEN, "And why did you come today, was it your idea to come?", "why_now"),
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
    # live test: these went to the LLM or the wrong entry
    (OPEN + [(D, "Can you describe the pain a bit more closely?"), (P, "Tight, in the middle of my chest, for two weeks now.")],
     "For two weeks. So, um, does this happen often, this kind of pain?", "frequency"),
    (OPEN + [(P, "Tight, in the middle of my chest, for two weeks now."),
             (D, "For two weeks. So, um, does this happen often, this kind of pain?")], "or is it the first?", NOT_QUESTION),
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
    (OPEN, "Before this started, how far could you walk without stopping?", "exercise_tolerance"),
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
    (OPEN, "Who drove you here today?", "arrival_company"),
    (OPEN, "What do you do for a living?", "occupation"),
    (OPEN, "Who do you live with?", "living_situation"),
    (OPEN, "Do you smoke?", "smoking"),
    (OPEN + [(D, "Do you smoke?"), (P, "A few times a week.")], "Really? How many cigarettes a day would you say, honestly?",
     "smoking_push"),
    (OPEN + [(D, "Do you smoke?"), (P, "Now and then, a few times a week.")], "And for how many years have you been smoking?",
     "smoking_push"),
    (OPEN, "Do you drink alcohol?", "alcohol"),
    (OPEN, "Do you drink much coffee?", "caffeine"),
    (OPEN, "Do you use any recreational drugs?", "recreational_drugs"),
    (OPEN, "Do you do any sport?", "activity_diet"),
    (OPEN, "Are you under a lot of stress at the moment?", "stress"),
    (OPEN, "How has your mood been lately?", "mood"),
    # not in the catalog: LLM
    (OPEN, "Do you have any pets?", OTHER),
    (OPEN, "What are your hobbies?", OTHER),
    (OPEN + [(D, "Do you take medication?"), (P, "Blood pressure tablets.")], "For how long?", OTHER),
    # not a question: doctor statements
    (OPEN, "Okay, I'm going to listen to your chest now.", NOT_QUESTION),
    (OPEN, "Thank you. We'll do an ECG and some blood tests to check your heart.", NOT_QUESTION),
    # patient answers that name a topic
    (OPEN + [(D, "Do you take any medication?")], "I take a tablet for my blood pressure, when I remember.", NOT_QUESTION),
    (OPEN + [(D, "Any heart problems in the family?")], "My dad had a heart attack when he was sixty-two.", NOT_QUESTION),
    (OPEN + [(D, "Do you drink alcohol?")], "A few pints at the weekend, that's all.", NOT_QUESTION),
    (OPEN + [(D, "Any allergies?")], "No allergies that I know of.", NOT_QUESTION),
    (OPEN + [(D, "Does this happen often?")], "Most days now, always on the stairs.", NOT_QUESTION),
    (OPEN + [(D, "Do you sleep well?")], "Yes, I sleep fine. I snore, apparently.", NOT_QUESTION),
    (OPEN + [(D, "How much do you weigh?")], "About ninety-eight kilos, and I'm one eighty.", NOT_QUESTION),
    (OPEN + [(D, "Any palpitations?")], "No, my heart doesn't race or anything.", NOT_QUESTION),
    (OPEN + [(D, "Do you drink coffee?")], "Tea mostly, six mugs a day on site.", NOT_QUESTION),
    (OPEN + [(D, "What worries you most?")], "I can't miss work, we've got a big job on.", NOT_QUESTION),
    (OPEN + [(D, "Is there anything you want to ask me?")], "Is it my heart, doctor?", NOT_QUESTION),
    # split questions
    (OPEN + [(D, "Do you have any past illnesses")], "in the last years?", NOT_QUESTION),
    (OPEN + [(D, "And what about your")], "family, any heart problems?", "family_history"),
    (OPEN + [(D, "Have you ever had")], "an ECG before?", "heart_tests"),
    (OPEN + [(D, "How long does the pain")], "usually last?", "episode_duration"),
    (OPEN + [(D, "Do you take any medication?"), (P, "Blood pressure tablets, sometimes forget."), (D, "Any allergies?")],
     "Sorry, which tablet did you say you take?", "medication"),
]


async def _self_check() -> None:
    case = get_case(DEFAULT_CASE_ID)
    by_id = {e.id: e for e in case.catalog}
    t = time.perf_counter()
    clips = await load_audio(key("DEEPGRAM_API_KEY"), case)
    gen_s = time.perf_counter() - t
    total = sum(len(b) for b in clips.values())
    print(f"audio: {len(clips)} clips, {total / 48000:.1f} s, {total / 1024:.0f} KiB, load took {gen_s:.1f} s")
    print(f"catalog: {len(case.catalog)} entries, {sum(e.in_briefing for e in case.catalog)} on the role brief")
    for e in case.catalog:  # the phone and the earbud rely on these limits
        if not 1 <= len(e.show.splitlines()) <= 3 or not 1 <= len(e.say.split()) <= 5:
            print(f"  check text length of {e.id}: show {e.show!r}, say {e.say!r}")
    untested = sorted(set(by_id) - {exp for _, _, exp in SCRIPT})
    print(f"entries without a self-check case: {untested or 'none'}")

    client = openai.AsyncOpenAI(api_key=key("OPENAI_API_KEY"))
    print(f"\n{'ok':3} {'expected':22} {'chosen':22} {'conf':>5} {'ms':>5}  turn")
    ms_all, ok, patient_hits = [], 0, 0
    for earlier, text, expected in SCRIPT:
        turns = [{"index": i, "role": r, "text": x} for i, (r, x) in enumerate(earlier)]
        turns.append({"index": len(turns), "role": None, "text": text})
        t = time.perf_counter()
        m = await classify(client, case, turns)
        ms = (time.perf_counter() - t) * 1000
        ms_all.append(ms)
        got = m.entry.id if m.entry else None
        good = got == expected if expected in by_id else got is None  # both catch-alls mean "LLM path"
        ok += good
        patient_hits += expected == NOT_QUESTION and got is not None
        mark = "" if m.entry or m.choice not in by_id else " (below threshold)"
        print(f"{'ok' if good else 'XX':3} {expected:22} {m.choice:22} {m.confidence:5.2f} {ms:5.0f}  {text}{mark}")
    warm = sorted(ms_all[1:])
    print(f"\naccuracy {ok}/{len(SCRIPT)}; non-questions that hit the catalog: {patient_hits}")
    print(f"latency ms: cold (first call) {ms_all[0]:.0f}; warm median {statistics.median(warm):.0f}, "
          f"p90 {warm[int(0.9 * (len(warm) - 1))]:.0f}, max {warm[-1]:.0f}")


if __name__ == "__main__":
    asyncio.run(_self_check())
