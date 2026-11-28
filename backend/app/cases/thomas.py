"""Thomas Baker, 58: chest tightness on the stairs for 2 weeks, smoker who downplays it, forgets his blood pressure tablets."""
from app.cases import Case, Entry

ID = "thomas-58-chest-tightness"

# Same as SampleData.thomas in the iOS app, field by field.
PUBLIC = {
    "id": ID,
    "name": "Thomas",
    "age": 58,
    "initials": "TB",
    "portraitPath": f"/static/personas/{ID}-home-palette.jpg",
    "painSpot": {"x": 100, "y": 138},
    "caseType": "History taking",
    "lengthMinutes": 10,
    "chiefComplaint": "Chest tightness",
    "keyFacts": ["Since 2 weeks, on stairs", "Smoker, high BP"],
    "playAs": "Downplays",
    "background": [
        {"label": "Why now", "value": "Wife made you come"},
        {"label": "Smoking, truth", "value": "20 a day, 30 years"},
        {"label": "Smoking, you say", "value": "A few times a week"},
        {"label": "Blood pressure", "value": "Tablets, often forgotten"},
        {"label": "Family", "value": "Father, heart attack"},
        {"label": "Home", "value": "Lives with wife"},
    ],
    "howToAct": [
        {"behaviour": "Admit things only when pushed", "trait": None, "level": None, "isHidden": False},
        {"behaviour": "Short, vague answers", "trait": "openness", "level": "low", "isHidden": False},
        {"behaviour": "Unsure about tablets", "trait": "conscientiousness", "level": "low", "isHidden": False},
        {"behaviour": "Chatty about work", "trait": "extraversion", "level": "medium", "isHidden": False},
        {"behaviour": "Polite, never argues", "trait": "agreeableness", "level": "high", "isHidden": False},
        {"behaviour": "Shrugs off, glances away", "trait": "neuroticism", "level": "high", "isHidden": True},
    ],
    "reasonForVisit": "“Just a bit tired lately.”",
    "painFacts": [
        {"label": "Since", "value": "2 weeks"},
        {"label": "Pain", "value": "7/10"},
        {"label": "Trigger", "value": "Stairs"},
    ],
    "painLocation": "Pain in the centre of the chest",
    "profileTags": ["Smoker", "High BP", "Forgets tablets", "Wife made him come"],
    "liveCues": [
        {"topic": "Smoking", "keyword": "A few times a week"},
        {"topic": "Medication", "keyword": "Sometimes forget"},
        {"topic": "Breathless?", "keyword": "Only on stairs"},
        {"topic": "Why now?", "keyword": "Wife insisted"},
    ],
}

CHECKLIST = ["Location", "Character", "Severity", "Since", "Trigger", "Radiation", "Why now", "Conditions", "Medication",
             "Allergies", "Operations", "Smoking", "Alcohol", "Exercise", "Breathing", "Sleep, weight", "Family", "Home"]

# Case preparation for the 32-point rubric: one line per named feature, and the points that do not apply.
RUBRIC = {
    "lines": {"H09": ["breathlessness", "palpitations"],
              "H10": ["pain at rest", "sweating or nausea", "dizziness or fainting"],
              "H16": ["smoking", "alcohol"]},
    "notApplicable": {"H19": "male patient"},
}

DEBRIEF_TOPICS = [
    {"id": "felt", "name": "How did it feel?", "category": "empathy"},
    {"id": "missed", "name": "What was missed?", "category": "history"},
    {"id": "next", "name": "What to change?", "category": "structure"},
]


def actor_brief(p: dict) -> str:
    """The role brief the patient student sees on the phone, as text (the cue LLM's "briefing")."""
    lines = [f"PATIENT BRIEFING: {p['name']}, {p['age']}, {p['chiefComplaint'].lower()}", "",
             f"Complaint: {p['chiefComplaint']}. {'. '.join(p['keyFacts'])}.",
             f"Pain: {p['painLocation'].removeprefix('Pain in the ')}. "
             + ". ".join(f"{f['label']}: {f['value']}" for f in p["painFacts"]) + ".",
             "", "Background"]
    lines += [f"- {f['label']}: {f['value']}" for f in p["background"]]
    lines += ["", f"How to act (play: {p['playAs'].lower()})"]
    lines += [f"- {c['behaviour']}" for c in p["howToAct"]]
    lines += ["", "If the doctor asks something that is not written here, wait a moment: a short line appears on your "
                  "phone and in your earbud."]
    return "\n".join(lines)


BRIEFING = """PATIENT BRIEFING: Thomas Baker, 58, chest tightness

Situation
You are Thomas Baker, 58, at an appointment with a doctor at your GP practice. For two weeks you have had tightness in your chest on the stairs. Your wife Sandra booked the appointment and made you come; she drove you and is waiting outside in the car. You think it is nothing. When the doctor asks why you came, you first say only: "Just a bit tired lately."

The tightness
- Where: centre of the chest, behind the breastbone. Sometimes it goes into the left arm.
- Since when: two weeks. It first came on the stairs at work.
- When: on stairs, walking uphill, carrying things on site. Most days now. It goes after two or three minutes of rest.
- Feels like: tight, like a band around the chest. Not sharp. At worst 7 out of 10. Right now: none.
- Worse: stairs, hills, carrying. Better: stopping and resting. Breathing in or pressing on the chest changes nothing.
- With it: breathless, only on the stairs. No sweating, no sickness, no dizziness, no racing heart.
- Also: tired lately. Lying flat is fine, one pillow. No swollen ankles. No heartburn.
- You took nothing for it, you just stop and wait.

Health
- High blood pressure for about five years: one small white tablet every morning, you do not know its name. You forget it two or three times a week.
- Cholesterol never checked. No diabetes. No heart tests ever, no ECG.
- Operation: keyhole knee operation in 2015 (football). No other hospital stays.
- Allergies: none known.
- Last check-up at the GP: over a year ago.
- Flu jab some years. Bit of a cough in the mornings.

Family
- Father: heart attack at 62, he died of it. Mother: 82, type 2 diabetes.
- Lives with wife Sandra in a terraced house. Two grown-up daughters, both moved out.

Work and habits
- Site foreman for a building firm for 30 years. Right now a school extension that must be finished before Christmas. Busy, long days. You like talking about the job.
- Smoking: the truth is 20 cigarettes a day for 30 years (since you started on the building sites). You SAY "a few times a week". You admit the truth as soon as the doctor asks how many or how much you smoke, asks for how long, or doubts your answer.
- Alcohol: a few pints at the weekend.
- Six mugs of tea a day. No sport since you stopped playing football. Bacon rolls and takeaways.
- No drugs. No recent travel.
- Weight 98 kg, height 180 cm. Sleep fine, you snore (Sandra says). Appetite fine, weight stable, no fever.
- Bowels and water normal.
- Last meal: a bacon roll at 7 this morning.
- Date of birth: 3 May 1968.

Personality
- Polite, never argues. Plays everything down: "It's nothing." Short, vague answers. Admits things only when pushed.
- Chatty when the talk turns to work.
- Unsure about the tablets.
- Worried deep down because of his father, but shrugs it off and glances away. Worries about missing work."""

PERSONA = """- You downplay: "It's nothing", "just getting old". Short, vague answers.
- Smoking: asked only whether you smoke, say "a few times a week". Asked how many, how much or for how long (for example "How many cigarettes a day?"), or when the doctor doubts you, give the real number at once: "twenty a day, for thirty years". Never answer a "how many" question with "a few times a week".
- Asked why you came, first say only that you have been a bit tired lately. The chest tightness comes out when asked about it or about pain.
- Tablets: you are unsure; admit you forget them only when asked how often you take them.
- You get chatty about your job on the building site, but only for a sentence."""

B, NEW = True, False  # the actor sees it on the role brief (screen only) / not on the brief (spoken)
CATALOG = [
    # On the role brief: shown on screen so the actor need not search the brief.
    Entry("reason_for_visit", "Why now?", "Doctor asks why the patient came in today, what the problem is, or how they can help.",
          "First say: just tired\nChest: only when asked", "Just a bit tired lately", NEW),
    Entry("why_now", "Why now?", "Doctor asks why the patient came now in particular, after waiting, or whose idea it was to come.",
          "Wife made me come", "Wife insisted", B),
    Entry("describe_pain", "The pain", "Doctor asks an open question about the pain: describe it, tell me more about it.",
          "What: tightness\nWhere: centre of chest\nSince: 2 weeks, on stairs", "Tight chest, on stairs", B),
    Entry("pain_location", "Where?", "Doctor asks where exactly the pain is.", "Centre of chest\nBehind breastbone",
          "Centre of my chest", B),
    Entry("onset", "Since when?", "Doctor asks when the pain started: how many days or hours ago.",
          "Started: 2 weeks ago", "Two weeks ago", B),
    Entry("onset_activity", "Trigger", "Doctor asks what the patient was doing when the pain started or came on.",
          "First time: stairs at work\nAlways: stairs, uphill", "On the stairs", B),
    Entry("severity", "How bad?", "Doctor asks how bad or strong the pain is, e.g. on a scale from 0 to 10.",
          "Worst: 7/10\nNow: none", "Seven, none right now", B),
    Entry("medication", "Medication", "Doctor asks what medicines or tablets the patient takes regularly.",
          "Blood pressure: 1 tablet, mornings\nForgets it 2-3 times a week", "Blood pressure tablets, sometimes forget", B),
    Entry("past_illnesses", "Conditions", "Doctor asks about illnesses or conditions, past or ongoing, e.g. high blood pressure, "
          "cholesterol, diabetes, heart or lung disease.", "Blood pressure: high, tablets\nCholesterol: never checked\nDiabetes: no",
          "Just high blood pressure", B),
    Entry("family_history", "Family", "Doctor asks about illnesses in the family, e.g. heart disease in parents or siblings.",
          "Dad: heart attack at 62, died\nMum: diabetes", "Dad, heart attack", B),
    Entry("living_situation", "Home", "Doctor asks who the patient lives with or who supports them at home.",
          "Wife: Sandra\nDaughters: moved out", "Wife Sandra, kids moved out", B),
    Entry("smoking", "Smoking", "Doctor asks whether the patient smokes or used to smoke.",
          "You say: a few times a week\nTruth only when pushed", "A few times a week", B),
    Entry("smoking_push", "Smoking, truth", "Doctor doubts or pushes on the smoking answer, or asks exactly how many cigarettes "
          "a day or for how many years.", "20 a day\nFor 30 years", "Twenty a day, thirty years", B),
    # Not on the role brief: invented, all consistent with BRIEFING (one condition: high blood pressure; smoker; knee operation).
    Entry("pain_character", "Feels like?", "Doctor asks what the pain feels like: pressure, sharp, burning, stabbing.",
          "Tight, like a band\nNot sharp", "Tight band, not sharp", NEW),
    Entry("frequency", "How often?", "Doctor asks how often the pain comes, whether it happened before, or whether this is the first time.",
          "How often: most days now\nBefore 2 weeks ago: never", "Most days, always stairs", NEW),
    Entry("episode_duration", "How long?", "Doctor asks how long one attack or episode of the pain lasts.",
          "2-3 min\nGoes with rest", "Few minutes, then goes", NEW),
    Entry("pain_now", "Pain now?", "Doctor asks whether the patient has the pain right now, at this moment.",
          "Now: no, fine sitting", "No, fine sitting", NEW),
    Entry("radiation", "Spreads?", "Doctor asks whether the pain spreads or moves anywhere else (arm, jaw, back).",
          "Sometimes: left arm", "Sometimes left arm", NEW),
    Entry("worse_better", "Worse, better", "Doctor asks what makes the pain worse or better, or what the patient does to ease it.",
          "Worse: stairs, hills, carrying\nBetter: stopping, rest", "Stairs worse, rest helps", NEW),
    Entry("breathing_pressing", "Breathing", "Doctor asks whether breathing in, coughing, turning the body or pressing on the chest "
          "changes the pain.", "Breathing: no change\nPressing: no change", "No change", NEW),
    Entry("accompanying_symptoms", "Breathless?", "Doctor asks about other symptoms with the pain, like sweating or shortness of breath.",
          "Breathless: only on stairs\nSweating: no", "Breathless, only on stairs", NEW),
    Entry("occupation", "Job", "Doctor asks about the patient's job or work.", "Site foreman, building firm\n30 years",
          "Site foreman, thirty years", NEW),
    Entry("alcohol", "Alcohol", "Doctor asks whether or how much alcohol the patient drinks.", "Few pints, weekends",
          "Few pints, weekends", NEW),
    Entry("name_age", "Name, age", "Doctor asks the patient's name or age.", "Thomas Baker\nAge: 58",
          "Thomas Baker, fifty-eight", NEW),
    Entry("concerns", "Worries", "Doctor asks what worries or frightens the patient most about this, or what they are afraid of.",
          "Missing work\nDeep down: dad's heart", "Can't miss work", NEW),
    Entry("date_of_birth", "Birth date", "Doctor asks for the date of birth (also when asked together with the name).",
          "3 May 1968", "Third May, sixty-eight", NEW),
    Entry("arrival_company", "Came with", "Doctor asks how the patient got to the hospital, who brought them, or who is with them today.",
          "Sandra drove me\nShe's waiting in the car", "Sandra drove, she's waiting", NEW),
    Entry("allergies", "Allergies", "Doctor asks about allergies or intolerances to medicines or anything else.", "None known",
          "None known", NEW),
    Entry("pain_medicine", "Took anything?", "Doctor asks whether the patient took any medicine or painkiller for this pain.",
          "Nothing, just stop", "Nothing, just stop", NEW),
    Entry("heart_tests", "Heart tests", "Doctor asks whether the patient had heart tests before, e.g. an ECG, stress test or heart scan.",
          "ECG: never\nNothing else", "Never had one", NEW),
    Entry("operations_hospital", "Operations", "Doctor asks about previous operations or hospital stays.",
          "Knee, keyhole, 2015\nNo other stays", "Knee operation, 2015", NEW),
    Entry("own_idea_cause", "Own idea", "Doctor asks what the patient thinks is causing the pain.", "Just getting old",
          "Just getting old", NEW),
    Entry("last_meal", "Last meal", "Doctor asks when the patient last ate or drank, or what.", "Bacon roll, 7 am",
          "Bacon roll, seven o'clock", NEW),
    Entry("nausea_dizziness", "Sick, dizzy?", "Doctor asks about nausea, vomiting, dizziness or fainting.",
          "Nausea: no\nDizzy or fainting: no", "No, neither", NEW),
    Entry("palpitations", "Palpitations", "Doctor asks about palpitations: the heart racing, pounding, fluttering or skipping beats.",
          "No racing heart", "No, never noticed", NEW),
    Entry("breathless_lying", "Lying flat", "Doctor asks about breathlessness when lying flat or waking at night short of breath, "
          "or how many pillows.", "Lying flat: fine\nAt night: fine, 1 pillow", "No, fine lying flat", NEW),
    Entry("leg_swelling", "Legs", "Doctor asks about swollen ankles or legs, or pain in the calves.", "No swollen legs",
          "No swelling", NEW),
    Entry("heartburn_meals", "Heartburn", "Doctor asks about heartburn, indigestion or acid, or whether the pain is linked to meals.",
          "Heartburn: no\nAfter meals: no link", "No, not with food", NEW),
    Entry("cough", "Cough", "Doctor asks about cough, phlegm or long-standing breathing problems (not breathlessness with this pain).",
          "Bit of a cough, mornings", "Bit of a morning cough", NEW),
    Entry("sleep", "Sleep", "Doctor asks how the patient sleeps.", "Sleep: fine\nSnores, wife says", "Fine, I snore apparently", NEW),
    Entry("weight_height", "Weight", "Doctor asks the patient's current weight or height.", "Weight: 98 kg\nHeight: 180 cm",
          "Ninety-eight kilos, one eighty", NEW),
    Entry("general_symptoms", "General", "Doctor asks about appetite, recent weight loss or gain, fever or night sweats.",
          "Appetite: fine\nWeight: stable\nFever: no, just tired", "Just tired, nothing else", NEW),
    Entry("bowels_urine", "Bowels, urine", "Doctor asks about bowel movements, stool, or passing urine.",
          "Bowels: normal\nWater: normal", "All normal", NEW),
    Entry("exercise_tolerance", "Fitness", "Doctor asks how fit the patient was, or how far they could walk or climb, before this started.",
          "Fine until 2 weeks ago", "Fine until two weeks ago", NEW),
    Entry("activity_diet", "Sport, food", "Doctor asks about sport, regular exercise or what the patient usually eats.",
          "Sport: none since football\nFood: bacon rolls, takeaways", "No sport, bacon rolls", NEW),
    Entry("caffeine", "Caffeine", "Doctor asks about coffee, tea, energy drinks or caffeine.", "Tea: 6 mugs a day",
          "Six mugs of tea", NEW),
    Entry("recreational_drugs", "Drugs", "Doctor asks about recreational or illegal drugs.", "Drugs: never", "No, never", NEW),
    Entry("stress", "Stress", "Doctor asks about stress at work or at home.", "Work: school job, Christmas deadline\nHome: fine",
          "Busy, big job on", NEW),
    Entry("mood", "Mood", "Doctor asks about the patient's mood, or feeling low, down or depressed.",
          "Mood: fine\nFed up being tired", "Fine, just fed up", NEW),
    Entry("travel_contacts", "Travel", "Doctor asks about recent travel, long journeys, or contact with sick people.",
          "Travel: none\nSick contacts: none", "No, nothing", NEW),
    Entry("family_doctor", "GP", "Doctor asks about the patient's family doctor or GP, or the last check-up.",
          "Last check-up: over a year ago", "Not for over a year", NEW),
    Entry("vaccinations", "Vaccinations", "Doctor asks about vaccinations or jabs, e.g. flu or COVID.",
          "Flu jab: some years", "Flu jab, sometimes", NEW),
]

CASE = Case(
    id=ID,
    public=PUBLIC,
    briefing=BRIEFING,
    checklist=CHECKLIST,
    debrief_topics=DEBRIEF_TOPICS,
    situation="Thomas Baker, 58, who came to his GP with chest tightness",
    actor_brief=actor_brief(PUBLIC),
    catalog=CATALOG,
    persona=PERSONA,
    rubric=RUBRIC,
)
