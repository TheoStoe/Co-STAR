"""Practice cases: the app data (PatientCase JSON), the briefing for the LLMs, the cue catalog, checklist and debrief topics."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Entry:
    """One expected doctor question with the patient's prepared cue."""
    id: str
    topic: str            # short card label on the patient phone, e.g. "Smoking"
    description: str      # for the classifier
    show: str             # longer screen text, "Label: value" lines (kept from the prototype, not sent yet)
    say: str              # spoken key words = the cue keyword, at most 5 words
    in_briefing: bool     # the actor sees this fact on the role brief: screen only, no audio


@dataclass(frozen=True)
class Case:
    id: str
    public: dict              # the PatientCase JSON of API.md section 3
    briefing: str             # full text for the LLMs (scoring, AI patient)
    checklist: list[str]      # history checklist item names for scoring, in order
    debrief_topics: list[dict]  # [{id,name,category}]
    # Voice only:
    situation: str = ""       # one line for the classifier, e.g. "Thomas Baker, 58, who came ..."
    actor_brief: str = ""     # what the patient student sees, as text: the "briefing" of the cue LLM
    catalog: list[Entry] = field(default_factory=list)
    persona: str = ""         # extra acting rules for the AI patient
    voice: str = ""           # Aura-2 voice of the AI patient; empty means the default voice
    voice_speed: str = ""     # speaking rate for that voice; empty means the default rate
    # Rubric scoring only: {"lines": {"H09": [...], "H10": [...], "H16": [...]}, "notApplicable": {point: reason}}
    rubric: dict = field(default_factory=dict)

    @property
    def prepared_facts(self) -> list[str]:
        """Catalog facts the actor does not see, as "topic: cue", so the cue LLM stays consistent with them."""
        return [f"{e.id.replace('_', ' ')}: {e.say}" for e in self.catalog if not e.in_briefing]


from app.cases import thomas  # noqa: E402  (needs Case and Entry above)

CASES: dict[str, Case] = {thomas.CASE.id: thomas.CASE}
DEFAULT_CASE_ID: str = thomas.CASE.id

from app.cases.sample_personas import load_cases  # noqa: E402

CASES.update((case.id, case) for case in load_cases())


def get_case(case_id: str) -> Case:
    return CASES[case_id]
