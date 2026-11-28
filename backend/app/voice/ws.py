"""The session WebSocket of API.md section 4."""
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.cases import get_case
from app.voice.common import log
from app.voice.room import ROLES, Room

router = APIRouter()
rooms: dict[str, Room] = {}

CLOSE_BAD_ROLE = 4400
CLOSE_WRONG_DEVICE = 4403
CLOSE_UNKNOWN = 4404


def core():
    from app import scoring, store  # imported late: core's modules, and tests swap them
    return store, scoring


def get_room(session_id: str) -> Room | None:
    room = rooms.get(session_id)
    if room is None:
        store, scoring = core()
        row = store.get_session(session_id)
        if row is None:
            return None
        try:
            case = get_case(row.case_id)
        except KeyError:
            return None
        room = rooms[session_id] = Room(row, case, store, scoring)
    return room


@router.websocket("/v1/sessions/{session_id}/ws")
async def session_ws(ws: WebSocket, session_id: str, device: str = "", role: str = ""):
    await ws.accept()  # a close code needs an accepted socket
    room = get_room(session_id)
    if room is None:
        return await ws.close(code=CLOSE_UNKNOWN, reason="unknown session")
    if role not in ROLES or (room.mode == "ai" and role == "patient"):
        return await ws.close(code=CLOSE_BAD_ROLE, reason="role must be patient or doctor")
    row = room.store.get_session(session_id)
    expected = getattr(row, f"{role}_device", None)
    if expected and device != expected:
        return await ws.close(code=CLOSE_WRONG_DEVICE, reason=f"another device is the {role} of this session")
    await room.join(role, ws)
    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            try:
                if msg.get("bytes") is not None:
                    await room.on_audio(role, msg["bytes"])
                    continue
                m = json.loads(msg.get("text") or "")
                if isinstance(m, dict):
                    await room.on_text(role, m)
            except ValueError:
                continue
            except Exception as e:  # one broken message must not end the phone's socket
                log(f"[{session_id}] message error: {e!r}")
    except WebSocketDisconnect:
        pass
    finally:
        await room.leave(role, ws)
        if room.phase == "finished" and not room.phones:
            rooms.pop(session_id, None)
            await room.close()
