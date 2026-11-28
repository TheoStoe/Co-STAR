"""Expose the five existing evaluation patients as practice personas.

Clinical briefings and scoring checklists stay in eval/samples (including their source
attribution). Only UI summaries and contemporary portrait styling are added here.
"""
import json
from pathlib import Path

from app.cases import Case

SAMPLES = Path(__file__).resolve().parents[2] / "eval" / "samples"
RUBRICS = SAMPLES.parent / "evaluation_sensitivity_test" / "cases"  # the prepared rubric per patient

# UI summaries of the supplied fictional histories, never copied from another patient.
# "voice" and "speed": the Aura-2 voice of the AI patient, picked to fit sex, age and personality.
PRESENTATION = {
    "s1-chest-pain-ryan": {
        "facts": ["Since 9 pm, after dinner", "Previous heart attacks"],
        "play": "Quiet, embarrassed", "tags": ["Shift worker", "Worried", "Evasive about drugs"],
        "pain": [("Since", "This evening"), ("Pain", "1/10 now"), ("Trigger", "Food, lying down")],
        "location": "Burning behind the breastbone", "spot": {"x": 100, "y": 138},
        "voice": "aura-2-arcas-en", "speed": "1.0",
    },
    "s2-breathlessness-claudia": {
        "facts": ["Worse for two weeks", "Previous blood clots"],
        "play": "Anxious, short phrases", "tags": ["Teacher", "Mother of two", "Breathless at rest"],
        "pain": [("Since", "Worse for 2 weeks"), ("Breathing", "Even at rest"), ("Trigger", "A few metres")],
        "location": "Breathlessness, not chest pain", "spot": None,
        "voice": "aura-2-juno-en", "speed": "0.9",
    },
    "s3-flank-pain-emily": {
        "facts": ["Urinary symptoms for two days", "Left flank pain since last night"],
        "play": "Chatty, sometimes embarrassed", "tags": ["Student", "Worried about exam", "Previous kidney stones"],
        "pain": [("Since", "Last night"), ("Pain", "6/10"), ("Trigger", "Movement")],
        "location": "Left flank below the ribs, towards the back", "spot": {"x": 125, "y": 195},
        "voice": "aura-2-delia-en", "speed": "1.1",
    },
    "s4-abdominal-pain-daniel": {
        "facts": ["Since yesterday afternoon", "Pain through to the back"],
        "play": "In pain, impatient", "tags": ["Software developer", "Short answers", "Wants pain relief"],
        "pain": [("Since", "Yesterday"), ("Pain", "9/10"), ("Better", "Leaning forward")],
        "location": "Upper abdominal pain extending to the back", "spot": {"x": 100, "y": 180},
        "voice": "aura-2-hermes-en", "speed": "1.05",
    },
    "s5-headache-margaret": {
        "facts": ["Sudden onset today", "Drooping right eyelid"],
        "play": "Frightened, quiet", "tags": ["Retired", "Gardener", "Needs plain language"],
        "pain": [("Since", "3 pm today"), ("Pain", "10/10"), ("Trigger", "Lifting compost")],
        "location": "Severe headache, initially at the back of the head", "spot": {"x": 100, "y": 36},
        "voice": "aura-2-athena-en", "speed": "0.9",
    },
}


def _sections(briefing: str) -> dict[str, list[str]]:
    sections, heading = {}, ""
    for line in briefing.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("- "):
            sections.setdefault(heading, []).append(line[2:])
        elif not line.startswith(("PATIENT BRIEFING:", "Opening line:")):
            heading = line
    return sections


def load_cases() -> list[Case]:
    cases = []
    for path in sorted(SAMPLES.glob("*.json")):
        sample = json.loads(path.read_text())
        source, view = sample["case"], PRESENTATION[sample["id"]]
        sections = _sections(source["briefing"])
        prepared = json.loads((RUBRICS / path.name).read_text(encoding="utf-8"))["rubric"]
        personality = sections.get("Personality", [])
        public = {
            "id": sample["id"], "name": source["name"], "age": source["age"],
            "initials": "".join(word[0] for word in source["name"].split()),
            "portraitPath": f"/static/personas/{sample['id']}-home-palette.jpg",
            "painSpot": view["spot"],
            "caseType": "History taking", "lengthMinutes": 10,
            "chiefComplaint": source["chiefComplaint"], "keyFacts": view["facts"],
            "playAs": view["play"],
            "background": [{"label": heading, "value": "\n".join(facts)}
                           for heading, facts in sections.items() if heading != "Personality"],
            "howToAct": [{"behaviour": fact, "trait": None, "level": None, "isHidden": False}
                         for fact in personality],
            "reasonForVisit": source["openingLine"],
            "painFacts": [{"label": label, "value": value} for label, value in view["pain"]],
            "painLocation": view["location"], "profileTags": view["tags"], "liveCues": [],
        }
        cases.append(Case(
            id=sample["id"], public=public, briefing=source["briefing"],
            checklist=source["checklist"],
            debrief_topics=[{"id": "felt", "name": "How did it feel?", "category": "empathy"},
                            {"id": "missed", "name": "What was missed?", "category": "history"},
                            {"id": "next", "name": "What to change?", "category": "structure"}],
            situation=f"{source['name']}, {source['age']}, {source['chiefComplaint']}, at {source['setting']}",
            actor_brief=source["briefing"], persona="\n".join(personality),
            voice=view["voice"], voice_speed=view["speed"],
            rubric={"lines": prepared["lines"], "notApplicable": prepared["notApplicable"]},
        ))
    return cases
