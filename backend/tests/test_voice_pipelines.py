"""Voice: what the live cue session, the AI patient and the debrief listener send and store (fakes, no network)."""
import asyncio

from app.voice import ai_patient, cues, role_score
from app.voice.cues import CueSession, Part, Turn
from app.voice.debrief import DebriefListener
from voice_fakes import FakeRoom, FakeStore


class FakeTts:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.owner = None
        self.said: list[str] = []
        self.finished = False

    async def ensure(self):
        pass

    async def begin(self, owner):
        await self.stop_current()
        self.owner = owner

    async def say(self, text):
        self.said.append(text)

    async def finish(self, owner):
        self.finished = True

    async def stop_current(self):
        old, self.owner = self.owner, None
        if old:
            await old.end()

    async def close(self):
        pass


def entry(entry_id):
    return next(e for e in FakeRoom(FakeStore()).case.catalog if e.id == entry_id)


def done_part(text):
    p = Part(text, [])
    p.done_at, p.call_ms = 0.0, 100
    return p


def test_combined_cue_cards_audio_and_store():
    async def main():
        store = FakeStore()
        room = FakeRoom(store)
        s = CueSession(room)
        s.tts = FakeTts()
        cues.catalog_audio[room.case.id] = {"allergies": b"\x01\x00" * 4800, "smoking": b"\x02\x00" * 10}
        turn = Turn(0)
        h = await s.send_cue(turn, [entry("smoking"), entry("allergies")], [done_part("a"), done_part("b")])
        await asyncio.gather(*s.tasks)
        cards = room.ws["patient"].json("cue")
        assert cards == [
            {"type": "cue", "id": 2, "topic": "Smoking", "keyword": "A few times a week", "spoken": False},
            {"type": "cue", "id": 1, "topic": "Allergies", "keyword": "None known", "spoken": True},
        ]
        assert h.id == 1 and h.text == "None known"
        start = room.ws["patient"].json("audio_start")
        assert start == [{"type": "audio_start", "audioId": 1, "kind": "cue", "sampleRate": 24000}]
        assert room.ws["patient"].json("audio_end") == [{"type": "audio_end", "audioId": 1}]
        assert sum(len(b) for b in room.ws["patient"].audio()) == 9600
        assert not room.ws["doctor"].sent  # cues never reach the doctor phone
        assert store.cues == [{"turnIndex": 0, "topic": "Smoking", "keyword": "A few times a week", "spoken": False},
                              {"turnIndex": 0, "topic": "Allergies", "keyword": "None known", "spoken": True}]
    asyncio.run(main())


def test_duplicate_cue_is_suppressed():
    async def main():
        s = CueSession(FakeRoom(FakeStore()))
        assert s.new_cue(0, "None known") is not None
        assert s.new_cue(1, "None known") is None
        assert s.new_cue(1, "Something else") is not None
    asyncio.run(main())


def test_finished_turn_is_stored_and_role_set():
    async def main():
        store = FakeStore()
        room = FakeRoom(store)
        s = CueSession(room)
        s.oai = None

        async def no_run(*a):
            pass
        s.run_turn = no_run
        await s.end_of_turn({}, "Hello, I'm Doctor Brown.", 0.0)
        await s.end_of_turn({}, "Hello doctor.", 0.0)
        assert store.get_turns("s1", "live") == [
            {"index": 0, "role": "doctor", "text": "Hello, I'm Doctor Brown.", "atSeconds": 1.5},
            {"index": 1, "role": None, "text": "Hello doctor.", "atSeconds": 1.5}]
        s.set_role(1, "patient")
        assert store.get_turns("s1", "live")[1]["role"] == "patient"
        assert room.changed_turns == [0, 1, 1]  # each stored turn, then the role of turn 1
    asyncio.run(main())


def test_role_score_is_the_average_of_all_ratings(monkeypatch):
    async def main():
        room = FakeRoom(FakeStore())
        s = CueSession(room)
        s.turns = [{"index": 0, "role": "doctor", "text": "Where is the pain?"}, {"index": 1, "role": "patient", "text": "Here."},
                   {"index": 2, "role": "doctor", "text": "Since when?"}, {"index": 3, "role": "patient", "text": "Two weeks."}]
        s.invented_facts.append("Paracetamol, only when bad")
        ratings, seen = iter([80, 50, None]), []

        async def fake_rate(client, case, turns, cues_given):
            seen.append(([t["index"] for t in turns], cues_given))
            return next(ratings)
        monkeypatch.setattr(role_score, "rate", fake_rate)
        await s.rate_role_play(1)
        await s.rate_role_play(3)
        await s.rate_role_play(3)  # an answer without a number leaves the scale alone
        assert room.ws["patient"].json("role_score") == [{"type": "role_score", "score": 80}, {"type": "role_score", "score": 65}]
        assert not room.ws["doctor"].sent
        assert seen[0] == ([0, 1], ["Paracetamol, only when bad"])  # the transcript up to the rated turn, cues without the catalog
    asyncio.run(main())


def test_role_score_parsing():
    assert role_score.parse_score("SCORE: 74") == 74
    assert role_score.parse_score("74") == 74
    assert role_score.parse_score("SCORE: 250") is None
    assert role_score.parse_score("no idea") is None


def make_ai(reply_sentences):
    store = FakeStore()
    room = FakeRoom(store, mode="ai", phones=("doctor",))
    ai = ai_patient.AiPatient(room)
    ai.tts = FakeTts()

    async def fake_stream(r, messages):
        r.llm = "fake"
        for s in reply_sentences:
            yield s
    ai.stream_llm = fake_stream
    return ai, room, store


def test_ai_answers_and_stores_both_turns():
    async def main():
        ai, room, store = make_ai(["Just a bit ", "tired lately. ", "Nothing ", "serious."])
        await ai.on_turn({"event": "EndOfTurn", "transcript": "What brings you in today?"}, 0.0)
        r = ai.reply
        await r.task
        assert ai.tts.said == ["Just a bit tired lately.", "Nothing serious."]
        await r.audio(b"\x00" * 4800)
        await r.end()
        doc = room.ws["doctor"]
        assert doc.json("audio_start") == [{"type": "audio_start", "audioId": r.id, "kind": "patient_voice", "sampleRate": 24000}]
        assert doc.json("speaking") == [{"type": "speaking", "active": True}]
        assert doc.json("audio_end") == [{"type": "audio_end", "audioId": r.id}]
        assert [(t["role"], t["text"]) for t in store.get_turns("s1", "live")] == [
            ("doctor", "What brings you in today?"), ("patient", "Just a bit tired lately. Nothing serious.")]
        assert room.changed_turns == [0, 1]
        # the mic hears the phone's speaker: ignored
        await ai.on_turn({"event": "EndOfTurn", "transcript": "nothing serious"}, 0.0)
        assert len(store.get_turns("s1", "live")) == 2
    asyncio.run(main())


def test_ai_barge_in_clears_audio():
    async def main():
        ai, room, store = make_ai(["I've been tired lately, doctor, it's probably just work. ", "We've got a big job on."])
        await ai.on_turn({"event": "EndOfTurn", "transcript": "How are you feeling?"}, 0.0)
        r = ai.reply
        await r.task
        await r.audio(b"\x00" * 48000)  # one second of audio still playing on the phone
        await ai.on_turn({"event": "Update", "transcript": "okay"}, 0.0)  # one word: a backchannel, no barge-in
        assert ai.reply is r
        await ai.on_turn({"event": "Update", "transcript": "probably just work"}, 0.0)  # its own echo
        assert ai.reply is r
        await ai.on_turn({"event": "StartOfTurn", "transcript": "Sorry, do you smoke"}, 0.0)
        doc = room.ws["doctor"]
        assert doc.json("audio_clear") == [{"type": "audio_clear"}]
        assert doc.json("speaking")[-1] == {"type": "speaking", "active": False}
        assert r.cancelled and ai.reply is None
    asyncio.run(main())


def test_debrief_ticks_covered_topics():
    async def main():
        store = FakeStore()
        store.add_session("s1")
        room = FakeRoom(store)
        listener = DebriefListener(room)
        answers = iter([("COVERED: none", "fake"), ("COVERED: missed, felt", "fake")])

        async def fake_ask(user):
            assert "Open topics" in user
            return next(answers)
        listener.ask = fake_ask
        await listener.on_turn({"event": "EndOfTurn", "transcript": "So, let's talk about what we missed."}, 0.0)
        await asyncio.gather(*listener.tasks)
        assert room.ticked == []
        await listener.on_turn({"event": "EndOfTurn", "transcript": "You never asked how much I smoke. I felt rushed."}, 0.0)
        await asyncio.gather(*listener.tasks)
        assert room.ticked == [("missed", True), ("felt", True)]
        assert room.ws["patient"].json("topic")[0] == {"type": "topic", "id": "missed", "isDone": True}
        assert [t["text"] for t in store.get_turns("s1", "debrief")] == [
            "So, let's talk about what we missed.", "You never asked how much I smoke. I felt rushed."]
        assert store.get_turns("s1", "debrief")[0]["role"] is None
    asyncio.run(main())


def test_ai_eager_draft_is_used_when_the_words_stay():
    async def main():
        ai, room, store = make_ai([])
        calls = []

        async def fake_stream(r, messages):
            calls.append(messages[-1]["content"])
            r.llm = "fake"
            for s in ["Fine, ", "thanks."]:
                yield s
        ai.stream_llm = fake_stream
        await ai.on_turn({"event": "EagerEndOfTurn", "transcript": "How are you"}, 0.0)
        await ai.on_turn({"event": "EndOfTurn", "transcript": "How are you?"}, 0.0)
        await ai.reply.task
        assert calls == ["How are you"] and ai.reply.eager
        assert ai.tts.said == ["Fine, thanks."]
        await ai.on_turn({"event": "EagerEndOfTurn", "transcript": "Do you"}, 0.0)
        await ai.on_turn({"event": "TurnResumed", "transcript": "Do you"}, 0.0)
        await ai.on_turn({"event": "EndOfTurn", "transcript": "Do you smoke?"}, 0.0)
        await ai.reply.task
        assert calls[-1] == "Do you smoke?" and not ai.reply.eager
    asyncio.run(main())


def test_cue_heard_by_the_recording_phone_is_not_a_turn():
    async def main():
        store = FakeStore()
        room = FakeRoom(store)
        s = CueSession(room)
        s.oai = None

        async def no_run(*a):
            pass
        s.run_turn = no_run
        h = s.new_cue(0, "Sometimes left arm")
        h.forwarded_at, h.audio_bytes = __import__("time").perf_counter(), 48000  # playing for one second
        s.observe("sometimes left arm", "StartOfTurn")
        await s.end_of_turn({}, "Sometimes left arm.", 0.0)
        assert store.get_turns("s1", "live") == []
        h.forwarded_at -= 5  # the cue ended long ago: the actor saying it aloud is a real turn
        s.observe("Sometimes left arm.", "StartOfTurn")
        await s.end_of_turn({}, "Sometimes left arm.", 0.0)
        assert [t["text"] for t in store.get_turns("s1", "live")] == ["Sometimes left arm."]
    asyncio.run(main())
