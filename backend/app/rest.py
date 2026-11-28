"""REST endpoints of API.md section 3."""
import importlib
from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app import overview, scoring, store

router = APIRouter()
DeviceID = Header(alias="X-Device-ID", min_length=1)


def _cases():
    return importlib.import_module("app.cases")  # voice's package; imported late so core runs without it


def _case(case_id: str):
    try:
        return _cases().get_case(case_id)
    except KeyError:
        raise HTTPException(404, f"Unknown case {case_id}")


def _session(session_id: str) -> store.SessionRow:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(404, "Unknown session")
    return session


class CreateBody(BaseModel):
    role: Literal["patient", "doctor"]
    partner: Literal["partner", "ai"] = "partner"
    caseId: str | None = None


class JoinBody(BaseModel):
    code: str


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/v1/cases")
def practice_cases():
    return [case.public for case in _cases().CASES.values()]


@router.get("/v1/cases/next")
def next_case():
    cases = _cases()
    return cases.get_case(cases.DEFAULT_CASE_ID).public


@router.post("/v1/sessions")
def create_session(body: CreateBody, device: str = DeviceID):
    if body.role == "doctor" and body.partner != "ai":
        raise HTTPException(422, "A doctor with a partner joins by code: POST /v1/sessions/join")
    case = _case(body.caseId or _cases().DEFAULT_CASE_ID)
    mode = "partner" if body.role == "patient" else "ai"
    session = store.create_session(case.id, mode, device, case.debrief_topics)
    return {"sessionId": session.id, "code": session.code, "case": case.public}


@router.post("/v1/sessions/join")
def join_session(body: JoinBody, device: str = DeviceID):
    session = store.find_open_session_by_code(body.code.replace(" ", ""))
    if session is None:
        raise HTTPException(404, "Unknown or finished code")
    if device == session.patient_device:
        raise HTTPException(409, "This phone already plays the patient")
    if session.doctor_device not in (None, device):
        raise HTTPException(409, "Another doctor phone already joined")
    store.set_doctor_device(session.id, device)
    return {"sessionId": session.id, "case": _case(session.case_id).public}


@router.get("/v1/sessions/{session_id}/debrief-topics")
def debrief_topics(session_id: str):
    _session(session_id)
    return store.get_topics(session_id)


def transcript(turns: list[dict]) -> list[dict]:
    """Live turns as TranscriptTurn; a turn without a role takes the other role than the turn before (doctor first)."""
    out, previous = [], None
    for t in turns:
        speaker = t["role"] or ("patient" if previous == "doctor" else "doctor")
        out.append({"id": t["index"], "speaker": speaker, "seconds": int(t["atSeconds"] or 0), "text": t["text"]})
        previous = speaker
    return out


@router.get("/v1/sessions/{session_id}/feedback")
async def feedback(session_id: str):  # async: it may start a scoring task in the event loop
    # patientCase and transcript are added here, not stored with the score, so older rows get them too.
    demo = overview.demo_feedback(session_id)
    if demo:
        return {**demo, "patientCase": _case(overview.DEMO_CASE_ID).public, "transcript": overview.DEMO_TRANSCRIPT}
    stored = store.get_feedback(session_id)
    session = _session(session_id)
    if stored:
        return {**stored, "patientCase": _case(session.case_id).public,
                "transcript": transcript(store.get_turns(session_id, "live"))}
    if session.phase == "finished":
        scoring.on_debrief_ended(session_id)  # no-op while scoring runs; restarts it if a restart lost it
    return JSONResponse({"status": "scoring"}, status_code=202)


@router.get("/v1/sessions")
def sessions(device: str = DeviceID):
    return overview.session_summaries(device)


@router.get("/v1/overview")
def get_overview(device: str = DeviceID):
    return overview.overview(device)
