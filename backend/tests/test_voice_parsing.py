"""Voice: case data, sentence splitting and the parsers of the LLM answers (no network)."""
import re
from pathlib import Path

from app.cases import DEFAULT_CASE_ID, get_case
from app.voice import ai_patient, cues, debrief, hints

SAMPLE_DATA = Path(__file__).resolve().parents[2] / "ios" / "CoStar" / "Services" / "SampleData.swift"
CASE = get_case(DEFAULT_CASE_ID)


def test_case_public_matches_the_app():
    p = CASE.public
    assert list(p) == ["id", "name", "age", "initials", "portraitPath", "painSpot", "caseType", "lengthMinutes", "chiefComplaint", "keyFacts", "playAs",
                       "background", "howToAct", "reasonForVisit", "painFacts", "painLocation", "profileTags", "liveCues"]
    swift = SAMPLE_DATA.read_text()
    thomas = swift[swift.index("static let thomas"):swift.index("// MARK: Simulation timing")]
    for value in [p["id"], p["name"], p["initials"], p["caseType"], p["chiefComplaint"], p["playAs"], p["reasonForVisit"],
                  p["painLocation"], *p["keyFacts"], *p["profileTags"]]:
        assert f'"{value}"' in thomas, value
    for f in p["background"] + p["painFacts"]:
        assert f'CaseFact(label: "{f["label"]}", value: "{f["value"]}")' in thomas
    for c in p["howToAct"]:
        assert f'ActingCue(behaviour: "{c["behaviour"]}"' in thomas
        if c["trait"]:
            assert f'trait: .{c["trait"]}, level: .{c["level"]}' + (", isHidden: true" if c["isHidden"] else "") in thomas


def test_checklist_and_topics_match_the_app():
    swift = SAMPLE_DATA.read_text()
    assert CASE.checklist == re.findall(r'ChecklistItem\("([^"]+)"', swift)
    ids = re.findall(r'DebriefTopic\(id: "(\w+)", name: "([^"]+)", category: \.(\w+)', swift)
    assert [(t["id"], t["name"], t["category"]) for t in CASE.debrief_topics] == ids


def test_catalog_entries_fit_the_phone():
    ids = [e.id for e in CASE.catalog]
    assert len(ids) == len(set(ids))
    for e in CASE.catalog:
        assert 1 <= len(e.say.split()) <= 5, e.id
        assert 1 <= len(e.show.splitlines()) <= 3, e.id
        assert e.topic and len(e.topic) <= 16, e.id
    smoking = {e.id: e for e in CASE.catalog}
    assert smoking["smoking"].say == "A few times a week"  # the downplayed version is what he says first
    assert "Twenty a day" in smoking["smoking_push"].say
    assert all("smoking" not in f for f in CASE.prepared_facts)  # both are on the role brief


def test_sentences_split_questions():
    assert cues.sentences("Do you have any allergies? When did you last eat?") == ["Do you have any allergies?", "When did you last eat?"]
    assert cues.sentences("Any allergies, and when did you last eat?") == ["Any allergies?", "when did you last eat?"]
    assert cues.sentences("It was 3.5 hours. Okay.") == ["It was 3.5 hours.", "Okay."]


def test_keyword_has_at_most_five_words():
    assert cues.keyword("one two three four five six") == "one two three four five"


def test_hint_parsing_and_topic():
    raw = "ROLE: doctor\nCHECK: current medicines, not in briefing\nBlood pressure tablet"
    role, hint = hints.parse_output(raw, "patient")
    assert (role, hint) == ("doctor", "Blood pressure tablet")
    assert not hints.is_in_briefing(raw)
    assert hints.check_topic(raw) == "Current medicines"
    assert hints.check_topic("ROLE: doctor\nCHECK: pets, invented fact\nOne dog") == "Pets"
    assert hints.is_in_briefing("ROLE: doctor\nCHECK: smoking, in briefing\nA few times a week")
    assert hints.parse_output("ROLE: patient\nCHECK: patient answer, no question\nNO_HINT", "doctor") == ("patient", None)
    assert hints.parse_output("no format at all", "doctor") == ("doctor", None)


def test_debrief_parse_is_limited_to_open_topics():
    assert debrief.parse_covered("COVERED: missed, next", {"missed", "next", "felt"}) == ["missed", "next"]
    assert debrief.parse_covered("COVERED: none", {"missed"}) == []
    assert debrief.parse_covered("COVERED: felt, missed", {"missed"}) == ["missed"]
    assert debrief.parse_covered("I think they covered missed", {"missed"}) == []


def test_echo_guard():
    said = "Just a bit tired lately, doctor. Nothing serious."
    assert ai_patient.is_echo("just a bit tired lately", said)
    assert ai_patient.is_echo("tired lately doctor", said)
    assert not ai_patient.is_echo("Do you smoke at all?", said)
    assert not ai_patient.is_echo("tired? how long have you been tired", said)


def test_messages_alternate_and_start_with_the_doctor():
    turns = [{"role": "patient", "text": "stray"}, {"role": "doctor", "text": "Hello."}, {"role": "doctor", "text": "How are you?"},
             {"role": "patient", "text": "Fine."}, {"role": "doctor", "text": "Do you smoke?"}]
    msgs = ai_patient.build_messages(turns)
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert msgs[0]["content"] == "Hello. How are you?"


def test_clean_removes_stage_directions():
    assert ai_patient.clean('*sighs* It\'s "nothing" (shrugs) really.') == "It's nothing really."
