"""Voice: room phases, message routing and the WebSocket endpoint, with fake store, scoring and pipelines."""
import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.cases import DEFAULT_CASE_ID, get_case
from app.voice import ws as ws_module
from app.voice.room import Room
from voice_fakes import FakePipeline, FakeScoring, FakeStore, FakeWS

PIPES = {"partner": FakePipeline, "ai": FakePipeline, "debrief": FakePipeline}


def make_room(mode="partner"):
    store, scoring = FakeStore(), FakeScoring()
    row = store.add_session("s1", mode=mode)
    FakePipeline.made = []
    return Room(row, get_case(DEFAULT_CASE_ID), store, scoring, pipelines=PIPES), store, scoring


async def settle():
    await asyncio.sleep(0)
    await asyncio.sleep(0)


def test_state_and_peer_joined():
    async def main():
        room, *_ = make_room()
        p, d = FakeWS(), FakeWS()
        await room.join("patient", p)
        assert p.json("state")[-1] == {"type": "state", "phase": "waiting", "peerJoined": False, "liveSeconds": 0}
        await room.join("doctor", d)
        assert p.json("state")[-1]["peerJoined"] and d.json("state")[-1]["peerJoined"]
        await room.leave("doctor", d)
        assert not p.json("state")[-1]["peerJoined"]
    asyncio.run(main())


def test_ai_session_peer_is_always_joined():
    async def main():
        room, *_ = make_room("ai")
        d = FakeWS()
        await room.join("doctor", d)
        assert d.json("state")[-1]["peerJoined"] is True
    asyncio.run(main())


def test_full_phase_flow():
    async def main():
        room, store, scoring = make_room()
        p, d = FakeWS(), FakeWS()
        await room.join("patient", p)
        await room.join("doctor", d)

        await room.on_text("patient", {"type": "start_live"})  # the doctor phone is the only microphone
        assert room.phase == "waiting" and p.json("error")
        await room.on_text("doctor", {"type": "start_live"})
        await settle()
        assert room.phase == "live" and store.phases == [("s1", "live")]
        assert p.json("state")[-1]["phase"] == "live" and d.json("state")[-1]["phase"] == "live"
        live = FakePipeline.made[0]
        assert live.started

        await room.on_audio("patient", b"p" * 2560)  # frames from the patient phone are ignored
        await room.on_audio("doctor", b"d" * 2560)
        assert live.frames == [b"d" * 2560]

        await room.on_text("patient", {"type": "playback_started", "audioId": 3})
        assert live.played == [{"type": "playback_started", "audioId": 3}]

        await room.on_text("patient", {"type": "end_live"})
        await room.on_text("doctor", {"type": "end_live"})  # both tapped End
        await settle()
        assert room.phase == "debrief" and scoring.live_ended == ["s1"]
        assert live.closed
        listener = FakePipeline.made[1]
        assert listener.started
        await room.on_audio("patient", b"y" * 2560)
        await room.on_audio("doctor", b"x" * 2560)
        assert listener.frames == [b"x" * 2560]

        await room.on_text("patient", {"type": "topic", "id": "missed", "isDone": True})
        assert store.get_topics("s1")[1]["isDone"] is True
        assert d.json("topic") == [{"type": "topic", "id": "missed", "isDone": True}] and not p.json("topic")
        await room.tick_topic("next", True, source=None)  # the listener: both phones
        assert p.json("topic")[-1]["id"] == "next" and d.json("topic")[-1]["id"] == "next"
        await room.on_text("doctor", {"type": "topic", "id": "nope", "isDone": True})
        assert d.json("error")

        await room.on_text("doctor", {"type": "end_debrief"})
        await settle()
        assert room.phase == "finished" and scoring.debrief_ended == ["s1"] and listener.closed
        assert [ph for _, ph in store.phases] == ["live", "debrief", "finished"]
        assert d.json("state")[-1]["phase"] == "finished"
    asyncio.run(main())


def test_end_live_before_live_changes_nothing():
    async def main():
        room, store, scoring = make_room()
        d = FakeWS()
        await room.join("doctor", d)
        await room.on_text("doctor", {"type": "end_live"})
        assert room.phase == "waiting" and not scoring.live_ended and not store.phases
    asyncio.run(main())


def test_reconnect_replaces_old_socket_and_recorder_leave_pauses():
    async def main():
        room, *_ = make_room()
        d1, d2, p = FakeWS(), FakeWS(), FakeWS()
        await room.join("patient", p)
        await room.join("doctor", d1)
        await room.on_text("doctor", {"type": "start_live"})
        await room.join("doctor", d2)
        assert d1.closed_code == 4001
        await room.leave("doctor", d1)  # the old socket's loop ends later: must not remove the new one
        assert room.has("doctor")
        assert d2.json("state")[-1]["phase"] == "live"
        await room.leave("patient", p)
        assert not FakePipeline.made[0].paused  # the patient phone does not record
        await room.leave("doctor", d2)
        assert FakePipeline.made[0].paused
    asyncio.run(main())


def test_ai_session_doctor_records():
    async def main():
        room, store, _ = make_room("ai")
        d = FakeWS()
        await room.join("doctor", d)
        await room.on_text("doctor", {"type": "start_live"})
        await room.on_audio("doctor", b"d" * 2560)
        assert room.phase == "live" and FakePipeline.made[0].frames == [b"d" * 2560]
    asyncio.run(main())


def test_live_seconds_counts_from_start_live():
    async def main():
        room, store, _ = make_room()
        await room.on_text("doctor", {"type": "start_live"})
        store.sessions["s1"].live_started_at = "2026-01-01T10:00:00+00:00"
        room.live_started = 1767261600.0
        assert room.live_seconds(1767261600.0 + 75.0) == 75.0
    asyncio.run(main())


def test_live_turns_go_to_the_doctor_phone():
    async def main():
        room, store, _ = make_room()
        p, d = FakeWS(), FakeWS()
        await room.join("patient", p)
        await room.join("doctor", d)
        store.add_turn("s1", "live", 0, "doctor", "Good morning.", 1.2)
        room.turn_changed(0)  # before live: nothing to show yet
        await settle()
        assert not d.json("turn")

        await room.on_text("doctor", {"type": "start_live"})
        room.turn_changed(0)
        await settle()
        store.add_turn("s1", "live", 1, None, "Morning, doctor.", 3.8)
        room.turn_changed(1)
        await settle()
        assert d.json("turn") == [
            {"type": "turn", "id": 0, "speaker": "doctor", "seconds": 1, "text": "Good morning."},
            {"type": "turn", "id": 1, "speaker": "patient", "seconds": 3, "text": "Morning, doctor."},  # fallback: after the doctor
        ]
        assert not p.json("turn")  # the transcript is for the doctor phone only

        store.add_turn("s1", "live", 2, None, "How can I help?", 5.0)
        store.set_turn_role("s1", "live", 1, "doctor")  # the classifier corrects turn 1
        room.turn_changed(1)
        await settle()
        assert [(m["id"], m["speaker"]) for m in d.json("turn")[2:]] == [(1, "doctor"), (2, "patient")]  # 2 follows 1's new role

        d2 = FakeWS()
        await room.join("doctor", d2)  # reconnect during live: the transcript so far
        assert [(m["id"], m["speaker"]) for m in d2.json("turn")] == [(0, "doctor"), (1, "doctor"), (2, "patient")]

        await room.on_text("doctor", {"type": "end_live"})
        store.add_turn("s1", "live", 3, "patient", "Late answer.", 9.0)
        room.turn_changed(3)
        await settle()
        assert len(d2.json("turn")) == 3  # not after live
        d3 = FakeWS()
        await room.join("doctor", d3)
        assert not d3.json("turn")
    asyncio.run(main())


@pytest.fixture
def client(monkeypatch):
    store, scoring = FakeStore(), FakeScoring()
    store.add_session("s1")
    store.add_session("ai1", mode="ai")
    monkeypatch.setattr(ws_module, "core", lambda: (store, scoring))
    monkeypatch.setattr(ws_module, "rooms", {})
    FakePipeline.made = []
    monkeypatch.setattr(Room, "__init__", _room_with_fakes(Room.__init__))
    app = FastAPI()
    app.include_router(ws_module.router)
    return TestClient(app)


def _room_with_fakes(init):
    def wrapped(self, row, case, store, scoring, pipelines=None):
        init(self, row, case, store, scoring, pipelines=PIPES)
    return wrapped


def close_code(client, url):
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect(url) as sock:
            sock.receive_json()
    return e.value.code


def test_ws_rejects_unknown_session_role_and_device(client):
    assert close_code(client, "/v1/sessions/nope/ws?device=dev-p&role=patient") == 4404
    assert close_code(client, "/v1/sessions/s1/ws?device=dev-p&role=nurse") == 4400
    assert close_code(client, "/v1/sessions/ai1/ws?device=dev-p&role=patient") == 4400
    assert close_code(client, "/v1/sessions/s1/ws?device=someone-else&role=patient") == 4403


def test_ws_state_and_start_live(client):
    # TestClient runs every socket in its own event loop (the server has one), so this drives one phone only;
    # two phones and routing are covered by the Room tests above. The patient phone is not connected: still recorded.
    with client.websocket_connect("/v1/sessions/s1/ws?device=dev-d&role=doctor") as doctor:
        assert doctor.receive_json() == {"type": "state", "phase": "waiting", "peerJoined": False, "liveSeconds": 0}
        doctor.send_json({"type": "start_live"})
        assert doctor.receive_json()["phase"] == "live"
        doctor.send_bytes(b"\x00" * 2560)
        doctor.send_json({"type": "end_live"})
        assert doctor.receive_json()["phase"] == "debrief"
    room = ws_module.rooms["s1"]
    assert FakePipeline.made[0].frames == [b"\x00" * 2560]
    assert room.phase == "debrief"
