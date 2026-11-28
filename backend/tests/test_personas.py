from auth_helpers import AUTH_HEADERS
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.cases import CASES, DEFAULT_CASE_ID
from app.main import app

BACKEND = Path(__file__).resolve().parents[1]


def test_all_existing_sample_patients_are_available_with_original_histories():
    assert len(CASES) == 6
    assert DEFAULT_CASE_ID == "thomas-58-chest-tightness"
    for path in (BACKEND / "eval" / "samples").glob("*.json"):
        sample = json.loads(path.read_text())
        case = CASES[sample["id"]]
        assert case.briefing == sample["case"]["briefing"]
        assert case.checklist == sample["case"]["checklist"]
        assert case.public["name"] == sample["case"]["name"]
        assert case.public["age"] == sample["case"]["age"]
        assert case.public["reasonForVisit"] == sample["case"]["openingLine"]
        assert case.public["howToAct"]


def test_case_selection_is_used_when_creating_a_session(monkeypatch, tmp_path):
    monkeypatch.setenv("COSTAR_DB", str(tmp_path / "personas.db"))
    with TestClient(app, headers=AUTH_HEADERS) as client:
        listed = client.get("/v1/cases")
        assert listed.status_code == 200
        assert {case["id"] for case in listed.json()} == set(CASES)
        assert client.get("/v1/cases/next").json()["id"] == DEFAULT_CASE_ID
        for case in listed.json():
            created = client.post("/v1/sessions", json={
                "role": "doctor", "partner": "ai", "caseId": case["id"]
            }, headers={"X-Device-ID": "persona-test"})
            assert created.status_code == 200
            assert created.json()["case"] == case
        assert client.post("/v1/sessions", json={
            "role": "doctor", "partner": "ai", "caseId": "missing"
        }, headers={"X-Device-ID": "persona-test"}).status_code == 404


def test_each_persona_has_a_served_portrait():
    with TestClient(app, headers=AUTH_HEADERS) as client:
        for case in CASES.values():
            response = client.get(case.public["portraitPath"])
            assert response.status_code == 200
            assert response.headers["content-type"] == "image/jpeg"
            assert response.content.startswith(b"\xff\xd8")


def test_breathlessness_does_not_inherit_thomas_chest_pain_marker():
    claudia = CASES["s2-breathlessness-claudia"].public
    assert claudia["painSpot"] is None
    assert "not chest pain" in claudia["painLocation"]
    assert CASES["s5-headache-margaret"].public["painSpot"]["y"] < 100
