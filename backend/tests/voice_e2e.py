"""End-to-end test of the voice WebSocket against a running backend (backend/.venv/bin/python -m app).

Builds speech with macOS `say` + ffmpeg in backend/test_audio/, connects like the phones and streams it in real time.

  .venv/bin/python tests/voice_e2e.py partner   doctor + patient phone (the doctor phone records), two-voice role-play
  .venv/bin/python tests/voice_e2e.py ai        doctor phone alone against the AI patient: replies, barge-in, latency
  .venv/bin/python tests/voice_e2e.py debrief   a short debrief recorded by the doctor phone: topics get ticked

Turns and cues are read back from the store (same database as the server), latency rows from logs/latency.jsonl.
"""
import argparse
import base64
import array
import asyncio
import hashlib
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
import wave
from pathlib import Path

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from app import config, store  # noqa: E402  (reads the server's database)
from app.cases import DEFAULT_CASE_ID, get_case  # noqa: E402

def auth_headers() -> dict[str, str]:
    password = config.key("COSTAR_TEST_PASSWORD")
    if not password:
        raise RuntimeError("Set COSTAR_TEST_PASSWORD before running the voice checks.")
    encoded = base64.b64encode(("tester:" + password).encode("utf-8")).decode("ascii")
    return {"Authorization": "Basic " + encoded}


AUDIO_DIR = BACKEND / "test_audio"
LOG_FILE = BACKEND / "logs" / "latency.jsonl"
RATE_IN, RATE_OUT = 16000, 24000
FRAME_BYTES, FRAME_S = 2560, 0.08  # 80 ms of 16 kHz s16le mono, as the phone sends it
GAP_S, CUE_WAIT_S, LEAD_S, TAIL_S = 1.2, 4.0, 0.5, 3.0
DUPLICATE_WINDOW_S = 10.0
VOICES = {"doctor": ["Daniel", "Fred", "Alex", "Tom"], "patient": ["Samantha", "Karen", "Moira", "Victoria"]}

# (speaker, text, expected cue: None, "catalog" = spoken stored cue, "llm" = spoken LLM cue, "briefing" = screen-only card,
#  optional {"ids": catalog entries that must be cued, "gap": pause after the line in s, "breath": pause between sentences})
PARTNER = [
    ("doctor", "Hello, I'm Doctor Brown, one of the doctors here at the practice. Nice to meet you.", None),
    ("patient", "Hello doctor. Nice to meet you too.", None),
    ("doctor", "What brings you here today?", "catalog"),
    ("patient", "Just a bit tired lately. My wife made me come. It's probably nothing.", None),
    ("doctor", "Where exactly do you feel the tightness?", "briefing"),
    ("patient", "In the middle of my chest. Mostly on the stairs.", None),
    ("doctor", "Does it go anywhere else, like your arm?", "catalog"),
    ("patient", "Sometimes into my left arm.", None),
    ("doctor", "Do you smoke at all?", "briefing"),
    ("patient", "A few times a week.", None),
    ("doctor", "Really? How many cigarettes a day would you say, honestly?", "briefing", {"breath": 0.15}),
    ("patient", "Alright. About twenty a day, for thirty years.", None),
    # Two questions in one breath: two cards, one audio. No "And": Flux joins "...? And when..." into one sentence.
    ("doctor", "Do you have any allergies? When did you last eat something?", "catalog", {"ids": ["allergies", "last_meal"], "breath": 0.15}),
    ("patient", "No allergies. I had a bacon roll at seven.", None),
    ("doctor", "Do you sleep well?", "catalog"),
    # The doctor asks on after only 150 ms: Flux probably merges answer and question into one turn.
    ("patient", "Yes, I sleep fine. I snore, apparently.", None, {"gap": 0.15}),
    ("doctor", "Have you ever had an operation or been in hospital?", "catalog", {"ids": ["operations_hospital"]}),
    ("patient", "Just my knee, years ago.", None),
    ("doctor", "Do you have any pets?", "llm"),
    ("patient", "Yes, just the one. My wife loves it.", None),
    ("doctor", "Thank you. I will examine you now.", None),
]

# Doctor lines for the AI patient; "barge" starts the line while the patient is still answering the one before.
AI_LINES = [
    ("Hello, I'm Doctor Brown. What brings you in today?", {}),
    ("I see. Have you had any pain or tightness in your chest?", {}),
    ("How many cigarettes do you smoke a day?", {}),
    ("Sorry to interrupt. Do you take any tablets regularly?", {"barge": 0.7}),
    ("Thank you, that is all for now.", {}),
]

DEBRIEF = [
    ("doctor", "Okay. Let's do the debrief now.", []),
    ("patient", "Sure. So how did that feel for you as the doctor?", []),
    ("doctor", "Honestly, I was nervous and I felt a bit rushed the whole time.", ["felt"]),
    ("patient", "You never asked how much I really smoke. You just took my word for it.", ["missed"]),
    ("doctor", "Right. Next time I will ask for the exact number of cigarettes and why he came today.", ["next"]),
]


# ---- audio ----

def trim_end(raw: bytes) -> bytes:
    a = array.array("h", raw[:len(raw) // 2 * 2])
    last = next((i for i in range(len(a) - 1, -1, -1) if abs(a[i]) > 300), len(a) - 1)
    return a[:last + 1].tobytes()


def pick_voice(speaker: str) -> str:
    listing = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, check=True).stdout
    names = {re.split(r"\s{2,}|\s\(", ln.strip())[0] for ln in listing.splitlines() if ln.strip()}
    for v in VOICES[speaker]:
        if v in names:
            return v
    sys.exit(f"None of the voices {VOICES[speaker]} is installed (see `say -v '?'`).")


def synth(speaker: str, text: str, breath: float | None = None) -> bytes:
    """16 kHz PCM of one line, cached in test_audio/."""
    voice = pick_voice(speaker)
    AUDIO_DIR.mkdir(exist_ok=True)
    path = AUDIO_DIR / f"line_{hashlib.sha1(json.dumps([voice, text, breath]).encode()).hexdigest()[:12]}.raw"
    if path.exists():
        return path.read_bytes()
    parts = re.split(r"(?<=[.?!])\s+", text) if breath is not None else [text]
    pcm = []
    with tempfile.TemporaryDirectory() as tmp:
        for j, x in enumerate(parts):
            aiff, raw = Path(tmp) / f"{j}.aiff", Path(tmp) / f"{j}.raw"
            subprocess.run(["say", "-v", voice, "-o", str(aiff), x], check=True)
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(aiff),
                            "-ar", str(RATE_IN), "-ac", "1", "-f", "s16le", str(raw)], check=True)
            pcm.append(trim_end(raw.read_bytes()) if breath is not None else raw.read_bytes())
    data = (b"\x00\x00" * int((breath or 0) * RATE_IN)).join(pcm)
    path.write_bytes(data)
    return data


def build_script(lines) -> bytes:
    pcm = bytearray(b"\x00\x00" * int(LEAD_S * RATE_IN))
    for line in lines:
        speaker, text, want = line[:3]
        o = line[3] if len(line) > 3 else {}
        pcm += synth(speaker, text, o.get("breath"))
        pcm += b"\x00\x00" * int(o.get("gap", CUE_WAIT_S if want else GAP_S) * RATE_IN)  # the actor waits for the cue
    return bytes(pcm)


def frames_of(pcm: bytes) -> list[bytes]:
    frames = [pcm[i:i + FRAME_BYTES] for i in range(0, len(pcm), FRAME_BYTES)]
    if frames:
        frames[-1] = frames[-1].ljust(FRAME_BYTES, b"\x00")
    return frames


def save_wav(name: str, data: bytes) -> Path:
    path = AUDIO_DIR / f"{name}.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE_OUT)
        w.writeframes(data[: len(data) - len(data) % 2])
    return path


# ---- phones ----

class Phone:
    """One phone's socket: records every message, collects audio per audioId, answers with playback_started."""

    def __init__(self, role: str, t0: float):
        self.role, self.t0 = role, t0
        self.msgs: list[tuple[float, dict]] = []
        self.audio: dict[int, bytearray] = {}
        self.audio_kind: dict[int, str] = {}
        self.audio_start_at: dict[int, float] = {}
        self.audio_end_at: dict[int, float] = {}
        self.current: int | None = None
        self.first_pending = False
        self.ws = None

    def log(self, msg: str):
        print(f"[{time.perf_counter() - self.t0:6.1f}s] {self.role:7} {msg}", flush=True)

    def of(self, kind: str) -> list[dict]:
        return [m for _, m in self.msgs if m.get("type") == kind]

    async def run(self, url: str):
        async with connect(url, additional_headers=auth_headers(), max_size=None) as ws:
            self.ws = ws
            try:
                async for raw in ws:
                    now = time.perf_counter()
                    if isinstance(raw, bytes):
                        if self.current is not None:
                            self.audio[self.current] += raw
                            if self.first_pending:
                                self.first_pending = False
                                await ws.send(json.dumps({"type": "playback_started", "audioId": self.current}))
                        continue
                    m = json.loads(raw)
                    self.msgs.append((now, m))
                    t = m.get("type")
                    if t == "audio_start":
                        self.current, self.first_pending = m["audioId"], True
                        self.audio[m["audioId"]] = bytearray()
                        self.audio_kind[m["audioId"]] = m.get("kind")
                        self.audio_start_at[m["audioId"]] = now
                    elif t == "audio_end":
                        self.audio_end_at[m["audioId"]] = now
                        data = self.audio.get(m["audioId"], b"")
                        p = save_wav(f"{self.audio_kind.get(m['audioId'])}_{m['audioId']}", bytes(data))
                        self.log(f"audio {m['audioId']} ({self.audio_kind.get(m['audioId'])}): {len(data) / 2 / RATE_OUT:.2f} s -> {p.relative_to(BACKEND)}")
                        if self.current == m["audioId"]:
                            self.current = None
                    elif t in ("cue", "topic", "error", "state", "audio_clear", "speaking"):
                        self.log(json.dumps(m))
            except ConnectionClosed as e:
                self.log(f"closed: {e.rcvd.code if e.rcvd else ''}")

    async def send(self, msg):
        await self.ws.send(msg if isinstance(msg, bytes) else json.dumps(msg))


async def wait_for(cond, timeout: float) -> bool:
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        if cond():
            return True
        await asyncio.sleep(0.05)
    return cond()


async def stream(phone: Phone, pcm: bytes):
    """Sends PCM in real time on an absolute schedule, so small delays do not add up."""
    start = time.perf_counter()
    for i, f in enumerate(frames_of(pcm)):
        delay = start + i * FRAME_S - time.perf_counter()
        if delay > 0:
            await asyncio.sleep(delay)
        await phone.send(f)


def ws_url(base: str, sid: str, device: str, role: str) -> str:
    return f"{base.replace('http', 'ws', 1)}/v1/sessions/{sid}/ws?device={device}&role={role}"


def log_rows(sid: str) -> list[dict]:
    if not LOG_FILE.exists():
        return []
    rows = [json.loads(x) for x in LOG_FILE.read_text().splitlines() if x.strip()]
    return [r for r in rows if r.get("session_id") == sid]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z']+", text.lower())


def median_line(name: str, vals: list) -> str:
    vals = [v for v in vals if isinstance(v, (int, float))]
    return f"{name:26} " + (f"median {statistics.median(vals):6.0f}  min {min(vals):6.0f}  max {max(vals):6.0f}  n {len(vals)}" if vals else "-")


class Checks:
    def __init__(self):
        self.items: list[tuple[bool, str]] = []

    def add(self, ok: bool, text: str):
        self.items.append((bool(ok), text))
        print(f"{'PASS' if ok else 'FAIL'}  {text}", flush=True)

    def summary(self) -> bool:
        passed = sum(ok for ok, _ in self.items)
        print(f"\n{passed}/{len(self.items)} checks passed")
        return passed == len(self.items)


# ---- modes ----

async def partner(base: str, http: httpx.AsyncClient) -> bool:
    pcm = build_script(PARTNER)
    pdev, ddev = f"e2e-p-{uuid.uuid4().hex[:6]}", f"e2e-d-{uuid.uuid4().hex[:6]}"
    r = (await http.post(f"{base}/v1/sessions", json={"role": "patient"}, headers={"X-Device-ID": pdev})).json()
    sid, code = r["sessionId"], r["code"]
    await http.post(f"{base}/v1/sessions/join", json={"code": code}, headers={"X-Device-ID": ddev})
    print(f"session {sid}, code {code}, audio {len(pcm) / 2 / RATE_IN:.1f} s")
    t0 = time.perf_counter()
    pat, doc = Phone("patient", t0), Phone("doctor", t0)
    tasks = [asyncio.create_task(pat.run(ws_url(base, sid, pdev, "patient")))]
    await wait_for(lambda: pat.of("state"), 5)
    tasks.append(asyncio.create_task(doc.run(ws_url(base, sid, ddev, "doctor"))))
    await wait_for(lambda: doc.of("state"), 5)
    await doc.send({"type": "start_live"})  # the doctor phone is the only microphone
    await wait_for(lambda: any(s["phase"] == "live" for s in doc.of("state")), 5)
    noise = asyncio.create_task(stream(pat, bytes(range(256)) * 40))  # the patient phone's frames must be ignored
    await stream(doc, pcm + b"\x00" * int(TAIL_S * RATE_IN * 2))
    await asyncio.sleep(3)  # last latency rows
    await doc.send({"type": "end_live"})  # any phone may end
    await wait_for(lambda: any(s["phase"] == "debrief" for s in pat.of("state")), 5)
    for t in tasks:
        t.cancel()

    turns = store.get_turns(sid, "live")
    cues = store.get_cues(sid)
    rows = {r["turn_index"]: r for r in log_rows(sid)}
    print("\n=== Turns (from the store) ===")
    for t in turns:
        cs = [f"{c['topic']}: {c['keyword']}{'' if c['spoken'] else ' (screen)'}" for c in cues if c["turnIndex"] == t["index"]]
        print(f"{t['index']:2} {t['role'] or '?':7} {t['atSeconds']:6.1f}s  {t['text']}" + (f"   -> {' | '.join(cs)}" if cs else ""))
    print("\n=== Latency (ms after Flux EndOfTurn; speech_end = last word to playback on the patient phone) ===")
    for path in ("catalog", "llm"):
        rs = [r for r in rows.values() if r["path"] == path and r.get("hint_id")]
        print(f"-- path {path} ({len(rs)} spoken cues)")
        for k in ("speech_end_to_audio_ms", "flux_eot_delay_ms", "classifier_ms", "llm_first_token_ms", "tts_first_byte_ms",
                  "audio_forwarded_ms", "playback_start_ms"):
            print("   " + median_line(k, [r.get(k) for r in rs]))

    print("\n=== Checks ===")
    c = Checks()
    case = get_case(DEFAULT_CASE_ID)
    by_id = {e.id: e for e in case.catalog}
    turn_cues = {t["index"]: [x for x in cues if x["turnIndex"] == t["index"]] for t in turns}

    def containing(text: str) -> list[int]:  # turns that hold most words of a line, also when merged with another line
        lw = set(words(text))
        return [t["index"] for t in turns if len(lw & set(words(t["text"]))) >= 0.6 * len(lw)]

    best: dict[int, list[int]] = {i: [] for i in range(len(PARTNER))}  # Flux may split or merge: each turn to its closest line
    for t in turns:
        tw = set(words(t["text"]))
        scores = [len(tw & set(words(line[1]))) / max(1, len(tw)) for line in PARTNER]
        if tw and max(scores) >= 0.5:
            best[scores.index(max(scores))].append(t["index"])

    for i, line in enumerate(PARTNER):
        speaker, text, want = line[:3]
        o = line[3] if len(line) > 3 else {}
        near_gap = "gap" in o or (i > 0 and "gap" in (PARTNER[i - 1][3] if len(PARTNER[i - 1]) > 3 else {}))
        tis = sorted(set(best[i]) | (set(containing(text)) if o.get("ids") or near_gap else set()))
        if not tis:
            c.add(False, f"{i:2} {speaker:7} no matching turn: {text[:50]}")
            continue
        got = [x for ti in tis for x in turn_cues[ti]]
        roles = [t["role"] for t in turns if t["index"] in tis]
        if speaker == "patient":
            merged = any(any(set(containing(PARTNER[j][1])) & set(tis)) for j in (i + 1,) if j < len(PARTNER))
            ok = merged or (not got and all(r in ("patient", None) for r in roles))
            c.add(ok, f"{i:2} patient turns {tis} roles {roles} no cue{' (merged with next line)' if merged else ''}: {text[:45]}")
            continue
        role_ok = "doctor" in roles
        if want is None:
            ok = not [x for x in got if x["spoken"]]
        elif want == "briefing":
            ok = bool(got) and not any(x["spoken"] for x in got)
        else:
            spoken = [x for x in got if x["spoken"]]
            paths = {rows[ti]["path"] for ti in tis if ti in rows}
            ok = bool(spoken) and want in paths
            if o.get("ids"):
                ok = ok and all(any(x["keyword"] == by_id[e].say for x in got) for e in o["ids"])
        desc = ", ".join(f"{x['topic']}: {x['keyword']}{'' if x['spoken'] else ' (screen)'}" for x in got) or "none"
        c.add(ok and role_ok, f"{i:2} doctor  turns {tis} roles {roles} want {want or 'no cue'}, got {desc}: {text[:45]}")
    spoken_keywords = [x["keyword"] for x in cues if x["spoken"]]
    c.add(len(spoken_keywords) == len(set(spoken_keywords)), f"no spoken cue twice: {spoken_keywords}")
    cue_msgs = pat.of("cue")
    c.add(len(cue_msgs) == len(cues), f"patient phone got {len(cue_msgs)} cue messages, store has {len(cues)}")
    c.add(all(len(m["keyword"].split()) <= 5 for m in cue_msgs), "every cue keyword has at most 5 words")
    # A spoken cue's audio has its id; the cards of a combined cue share the audio of the first spoken card.
    first_spoken = {}
    for m, x in zip(cue_msgs, cues):
        if m["spoken"]:
            first_spoken.setdefault(x["turnIndex"], m["id"])
    c.add(sorted(first_spoken.values()) == sorted(pat.audio) and all(pat.audio_kind[a] == "cue" for a in pat.audio),
          f"one cue audio per turn with spoken cues, id = first spoken card (cards {sorted(first_spoken.values())}, audio {sorted(pat.audio)})")
    c.add(not doc.audio and not doc.of("cue"), "the doctor phone got no cue and no audio")
    c.add(not pat.of("error") and not doc.of("error"), f"no error messages ({pat.of('error') + doc.of('error')})")
    return c.summary()


async def ai(base: str, http: httpx.AsyncClient) -> bool:
    ddev = f"e2e-ai-{uuid.uuid4().hex[:6]}"
    r = (await http.post(f"{base}/v1/sessions", json={"role": "doctor", "partner": "ai"}, headers={"X-Device-ID": ddev})).json()
    sid = r["sessionId"]
    print(f"AI session {sid}")
    lines = [(synth("doctor", text), o) for text, o in AI_LINES]
    t0 = time.perf_counter()
    doc = Phone("doctor", t0)
    task = asyncio.create_task(doc.run(ws_url(base, sid, ddev, "doctor")))
    await wait_for(lambda: doc.of("state"), 5)
    await doc.send({"type": "start_live"})
    await wait_for(lambda: any(s["phase"] == "live" for s in doc.of("state")), 5)
    silence = b"\x00" * FRAME_BYTES
    latencies, barge_ok = [], None
    await stream(doc, b"\x00\x00" * int(LEAD_S * RATE_IN))
    for i, (pcm, o) in enumerate(lines):
        n_before, clears_before = len(doc.audio_start_at), len(doc.of("audio_clear"))
        await stream(doc, pcm)
        spoke_end = time.perf_counter()
        barge_next = lines[i + 1][1].get("barge") if i + 1 < len(lines) else None
        # Keep the mic open with silence until the answer has played (or, before a barge-in line, has just started).
        while time.perf_counter() - spoke_end < 15:
            await doc.send(silence)
            await asyncio.sleep(FRAME_S)
            ids = list(doc.audio_start_at)[n_before:]
            if not ids:
                continue
            a, started = ids[0], doc.audio_start_at[ids[0]]
            if barge_next:
                if time.perf_counter() - started >= barge_next:
                    break
            elif a in doc.audio_end_at and time.perf_counter() > started + len(doc.audio[a]) / 2 / RATE_OUT + 0.8:
                break
        ids = list(doc.audio_start_at)[n_before:]
        if ids:
            latencies.append(round((doc.audio_start_at[ids[0]] - spoke_end) * 1000))
            print(f"   line {i}: first patient audio {latencies[-1]} ms after the doctor's last frame")
        else:
            print(f"   line {i}: NO patient audio")
        if o.get("barge"):
            barge_ok = len(doc.of("audio_clear")) > clears_before
    await doc.send({"type": "end_live"})
    await wait_for(lambda: any(s["phase"] == "debrief" for s in doc.of("state")), 5)
    task.cancel()

    turns = store.get_turns(sid, "live")
    rows = log_rows(sid)
    print("\n=== Turns (from the store) ===")
    for t in turns:
        print(f"{t['index']:2} {t['role'] or '?':7} {t['atSeconds']:6.1f}s  {t['text']}")
    print("\n=== Latency (ms) ===")
    print("   " + median_line("client: speech end -> audio", latencies))
    for k in ("speech_end_to_audio_ms", "flux_eot_delay_ms", "llm_first_token_ms", "first_sentence_ms", "audio_forwarded_ms", "playback_start_ms"):
        print("   " + median_line(k, [r.get(k) for r in rows]))
    print(f"   llm: {sorted({r.get('llm') for r in rows if r.get('llm')})}")

    print("\n=== Checks ===")
    c = Checks()
    kinds = set(doc.audio_kind.values())
    c.add(kinds == {"patient_voice"}, f"all audio is patient_voice ({kinds})")
    c.add(len(latencies) == len(AI_LINES), f"every doctor line got an answer ({len(latencies)}/{len(AI_LINES)})")
    c.add(all(len(doc.audio[a]) > RATE_OUT for a in doc.audio_end_at if a in doc.audio), "every finished answer has over 0.5 s of audio")
    sp = [m["active"] for m in doc.of("speaking")]
    c.add(sp and sp[0] is True and sp[-1] is False, f"speaking went true and back to false ({sp})")
    c.add(barge_ok, "barge-in sent audio_clear")
    roles = [t["role"] for t in turns]
    c.add(roles.count("doctor") == len(AI_LINES) and roles.count("patient") >= len(AI_LINES),
          f"store has {roles.count('doctor')} doctor and {roles.count('patient')} patient turns")
    if latencies:
        c.add(statistics.median(latencies) <= 1500, f"median speech end -> first audio {statistics.median(latencies):.0f} ms (goal ~1200)")
    c.add(not doc.of("error"), f"no error messages ({doc.of('error')})")
    return c.summary()


async def debrief(base: str, http: httpx.AsyncClient) -> bool:
    pdev, ddev = f"e2e-p-{uuid.uuid4().hex[:6]}", f"e2e-d-{uuid.uuid4().hex[:6]}"
    r = (await http.post(f"{base}/v1/sessions", json={"role": "patient"}, headers={"X-Device-ID": pdev})).json()
    sid = r["sessionId"]
    await http.post(f"{base}/v1/sessions/join", json={"code": r["code"]}, headers={"X-Device-ID": ddev})
    print(f"session {sid}")
    pcms = [synth(s, text) for s, text, _ in DEBRIEF]
    t0 = time.perf_counter()
    pat, doc = Phone("patient", t0), Phone("doctor", t0)
    tasks = [asyncio.create_task(pat.run(ws_url(base, sid, pdev, "patient"))),
             asyncio.create_task(doc.run(ws_url(base, sid, ddev, "doctor")))]
    await wait_for(lambda: pat.of("state") and doc.of("state"), 5)
    await doc.send({"type": "start_live"})
    await wait_for(lambda: any(s["phase"] == "live" for s in doc.of("state")), 5)
    await doc.send({"type": "end_live"})
    await wait_for(lambda: any(s["phase"] == "debrief" for s in pat.of("state")), 5)
    ticked_after: list[set] = []
    await stream(doc, b"\x00\x00" * int(LEAD_S * RATE_IN))
    for pcm in pcms:
        await stream(doc, pcm + b"\x00\x00" * int(2.5 * RATE_IN))  # time for EndOfTurn and the check
        ticked_after.append({m["id"] for m in doc.of("topic")})
    await asyncio.sleep(1.5)
    await pat.send({"type": "end_debrief"})
    await wait_for(lambda: any(s["phase"] == "finished" for s in doc.of("state")), 5)
    for t in tasks:
        t.cancel()

    print("\n=== Debrief turns (from the store) ===")
    for t in store.get_turns(sid, "debrief"):
        print(f"{t['index']:2} {t['atSeconds']:6.1f}s  {t['text']}")
    topics = store.get_topics(sid)
    print(f"topics: {[(t['id'], t['isDone']) for t in topics]}")
    print("\n=== Checks ===")
    c = Checks()
    expected: set = set()
    for (speaker, text, new), got in zip(DEBRIEF, ticked_after):
        expected |= set(new)
        c.add(got == expected, f"after \"{text[:50]}\": ticked {sorted(got)} (want {sorted(expected)})")
    c.add(all(t["isDone"] for t in topics), "all topics done in the store")
    c.add({m["id"] for m in pat.of("topic")} == {m["id"] for m in doc.of("topic")}, "both phones got the same topic messages")
    c.add(any(s["phase"] == "finished" for s in pat.of("state")), "end_debrief -> phase finished on both phones")
    c.add(not pat.of("error") and not doc.of("error"), f"no error messages ({pat.of('error') + doc.of('error')})")
    return c.summary()


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["partner", "ai", "debrief"])
    ap.add_argument("--url", default="http://localhost:8100")
    args = ap.parse_args()
    async with httpx.AsyncClient(timeout=10, headers=auth_headers()) as http:
        try:
            (await http.get(f"{args.url}/health")).raise_for_status()
        except httpx.HTTPError as e:
            sys.exit(f"Backend not reachable at {args.url}: {e}. Start it with backend/.venv/bin/python -m app")
        ok = await {"partner": partner, "ai": ai, "debrief": debrief}[args.mode](args.url, http)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    asyncio.run(main())
