"""Feeds a scripted two-voice conversation into the server like the page does and reports roles, hints and latency."""

import argparse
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
import wave
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

HERE = Path(__file__).resolve().parent
AUDIO_DIR = HERE / "test_audio"
RATE_IN, RATE_OUT = 16000, 24000
FRAME_BYTES, FRAME_S = 2560, 0.08          # 80 ms of 16 kHz s16le mono
GAP_S, HINT_WAIT_S, LEAD_S, TAIL_S = 1.2, 4.0, 0.5, 3.0

# (speaker, text, expected spoken hint: None = none, "catalog" = prepared cue, "llm" = Haiku,
#  "briefing" = catalog entry the briefing answers: screen note only, spoken via catalog with --speak-briefing,
#  optional {"ids": catalog entries that must be hinted, "gap": pause after the line in s,
#  "breath": pause between the sentences in s, as `say` pauses too long after "?"}); the patient never gets a hint.
SCRIPT = [
    ("doctor", "Hello, I'm Doctor Brown, one of the doctors in the emergency department. Nice to meet you.", None),
    ("patient", "Hello doctor. Nice to meet you too.", None),
    ("doctor", "What brings you here today?", "briefing"),
    ("patient", "I've got this pain in my chest. My wife made me come. It's probably nothing.", None),
    ("doctor", "Does this pain happen often, or is this the first time?", "briefing"),
    ("patient", "Four or five times since it started, always on the stairs.", None),
    ("doctor", "Do you smoke at all?", "briefing"),
    ("patient", "Yes, about twenty a day. I tried to stop twice.", None),
    ("doctor", "What medicine do you take at the moment?", "catalog"),
    ("patient", "Just a small pill for my blood pressure, every morning.", None),
    # Two questions in one breath: one combined hint, or two with --fast-hints. No "And": Flux joins "...? And when..."
    # into one sentence ("...allergies, and when...?"), which gets one entry only.
    ("doctor", "Do you have any allergies? When did you last eat something?", "catalog", {"ids": ["allergies", "last_meal"], "breath": 0.15}),
    ("patient", "No allergies. I had toast and tea at six this morning.", None),
    ("doctor", "Does anyone in your family have heart problems?", "catalog"),
    ("patient", "My dad had a heart attack when he was sixty.", None),
    ("doctor", "Do you sleep well?", "catalog"),
    # The doctor asks on after only 150 ms: Flux probably merges answer and question into one turn.
    ("patient", "Yes, I sleep fine. The pain never wakes me.", None, {"gap": 0.15}),
    ("doctor", "Have you ever had an operation or been in hospital?", "catalog", {"ids": ["operations_hospital"]}),
    ("patient", "No. Never had an operation in my life.", None),
    ("doctor", "Do you have any pets?", "llm"),
    ("patient", "Yes, just the one. My wife loves it.", None),  # neutral: Haiku invents the animal
    ("doctor", "Thank you. I will examine you now.", None),
]
VOICES = {"doctor": ["Daniel", "Fred", "Alex", "Tom"], "patient": ["Samantha", "Karen", "Moira", "Victoria"]}

STEPS = ["speech_end_to_audio_ms", "flux_eot_delay_ms", "eager_lead_ms", "classifier_ms", "classifier_call_ms", "llm_first_token_ms",
         "hint_text_sent_ms", "tts_first_byte_ms", "playback_start_ms", "client_delay_ms", "output_latency_ms"]
GROUPS = ["catalog early", "catalog", "llm"]
DUPLICATE_WINDOW_S = 10.0  # same as server.py: one cue text must not reach the page twice within this


def opts(line: tuple) -> dict:
    return line[3] if len(line) > 3 else {}


def group(row: dict) -> str:
    return "catalog early" if row.get("early") else row.get("path")


def trim_end(raw: bytes) -> bytes:
    """Cuts the silence `say` leaves after the last word."""
    a = array.array("h", raw[:len(raw) // 2 * 2])
    last = next((i for i in range(len(a) - 1, -1, -1) if abs(a[i]) > 300), len(a) - 1)
    return a[:last + 1].tobytes()


def synth(voice: str, text: str, tmp: str, name: str) -> bytes:
    aiff, raw = Path(tmp) / f"{name}.aiff", Path(tmp) / f"{name}.raw"
    subprocess.run(["say", "-v", voice, "-o", str(aiff), text], check=True)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(aiff),
                    "-ar", str(RATE_IN), "-ac", "1", "-f", "s16le", str(raw)], check=True)
    return raw.read_bytes()


def pick_voice(speaker: str) -> str:
    listing = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, check=True).stdout
    names = {re.split(r"\s{2,}|\s\(", ln.strip())[0] for ln in listing.splitlines() if ln.strip()}
    for v in VOICES[speaker]:
        if v in names:
            return v
    sys.exit(f"None of the voices {VOICES[speaker]} is installed (see `say -v '?'`).")


def build_wav() -> tuple[Path, list[dict]]:
    """Build (or reuse) the test WAV. Returns path and per-turn timing in the audio."""
    voices = {s: pick_voice(s) for s in VOICES}
    key = hashlib.sha1(json.dumps([SCRIPT, voices, GAP_S, HINT_WAIT_S]).encode()).hexdigest()[:10]
    AUDIO_DIR.mkdir(exist_ok=True)
    wav_path, meta_path = AUDIO_DIR / f"feed_{key}.wav", AUDIO_DIR / f"feed_{key}.json"
    if wav_path.exists() and meta_path.exists():
        return wav_path, json.loads(meta_path.read_text())
    print(f"Building test audio with voices doctor={voices['doctor']}, patient={voices['patient']} ...")
    pcm = bytearray(b"\x00\x00" * int(LEAD_S * RATE_IN))
    timing = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, (speaker, text, hint, *_) in enumerate(SCRIPT):
            start = len(pcm) / 2 / RATE_IN
            breath = opts(SCRIPT[i]).get("breath")
            if breath is None:
                pcm += synth(voices[speaker], text, tmp, str(i))
            else:  # one sentence at a time, joined by a short breath
                parts = [trim_end(synth(voices[speaker], x, tmp, f"{i}_{j}")) for j, x in enumerate(re.split(r"(?<=[.?!])\s+", text))]
                pcm += (b"\x00\x00" * int(breath * RATE_IN)).join(parts)
            timing.append({"i": i, "speaker": speaker, "start_s": round(start, 2), "end_s": round(len(pcm) / 2 / RATE_IN, 2)})
            # The actor waits for the hint in real life, so leave a longer pause.
            pcm += b"\x00\x00" * int(opts(SCRIPT[i]).get("gap", HINT_WAIT_S if hint else GAP_S) * RATE_IN)
    with wave.open(str(wav_path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE_IN); w.writeframes(bytes(pcm))
    meta_path.write_text(json.dumps(timing))
    return wav_path, timing


def read_pcm(path: Path) -> bytes:
    with wave.open(str(path), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, RATE_IN), "WAV must be 16 kHz mono s16"
        return w.readframes(w.getnframes())


def save_hint_wav(hint_id, data: bytearray) -> Path:
    path = AUDIO_DIR / f"hint_{hint_id}.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE_OUT)
        w.writeframes(bytes(data[: len(data) - len(data) % 2]))
    return path


def words(text: str) -> list[str]:
    return re.findall(r"[a-z']+", text.lower())


class Session:
    def __init__(self):
        self.t0 = time.perf_counter()
        self.turns: dict[int, dict] = {}
        self.hints: dict[int, dict] = {}
        self.notes: set[int] = set()  # turns that got a screen-only hint
        self.ids: dict[int, list[str]] = {}  # turn -> catalog entries hinted (spoken or screen)
        self.count: dict[int, int] = {}  # turn -> hint messages
        self.rows: list[dict] = []
        self.errors: list[str] = []
        self.listening = asyncio.Event()  # set on 'listening' or on an error, to stop waiting
        self.started = False
        self.audio_id = None          # hint currently streaming audio
        self.audio_buf = bytearray()
        self.awaiting_first = False

    def log(self, msg: str):
        print(f"[{time.perf_counter() - self.t0:6.1f}s] {msg}", flush=True)

    def finish_audio(self):
        if self.audio_id is not None:
            p = save_hint_wav(self.audio_id, self.audio_buf)
            self.log(f"  audio for hint {self.audio_id}: {len(self.audio_buf) / 2 / RATE_OUT:.2f} s -> {p.relative_to(HERE)}")
        self.audio_id, self.audio_buf, self.awaiting_first = None, bytearray(), False

    async def receive(self, ws):
        async for msg in ws:
            if isinstance(msg, bytes):
                if self.audio_id is None:
                    continue  # stray audio without audio_start
                self.audio_buf += msg
                if self.awaiting_first:
                    self.awaiting_first = False
                    await ws.send(json.dumps({"type": "playback_started", "hint_id": self.audio_id,
                                              "client_delay_ms": 0, "output_latency_ms": None}))
                continue
            try:
                await self.handle(ws, json.loads(msg))
            except Exception as e:  # one bad message must not end the test
                self.log(f"could not handle message {msg[:120]!r}: {e!r}")

    async def handle(self, ws, m: dict):
        t = m.get("type")
        if t == "hint":
            self.ids.setdefault(m["turn_index"], []).extend(m.get("catalog_ids") or [])
            self.count[m["turn_index"]] = self.count.get(m["turn_index"], 0) + 1
        if t == "ready":
            first = (m.get("briefing") or "").strip().splitlines()[:1]
            self.log(f"ready: briefing '{first[0] if first else ''}...', opening prompt: {m.get('opening_prompt')!r}")
        elif t == "status":
            self.log(f"status: {m.get('state')}")
            if m.get("state") == "listening":
                self.started = True
                self.listening.set()
        elif t == "partial":
            pass  # too noisy to print
        elif t == "turn":
            self.turns[m["turn_index"]] = {"text": m["text"], "role": m.get("role")}
            self.log(f"TURN {m['turn_index']}: {m['text']}")
        elif t == "role":
            self.turns.setdefault(m["turn_index"], {"text": ""})["role"] = m["role"]
            self.log(f"  role {m['turn_index']}: {m['role']}")
        elif t == "hint" and not m.get("spoken"):
            self.notes.add(m["turn_index"])  # briefing fact, no audio, not a spoken hint for the checks
            self.log(f"  SCREEN NOTE (turn {m['turn_index']}): {m['text']!r}")
        elif t == "hint":
            self.hints[m["hint_id"]] = {**m, "at": time.perf_counter()}
            self.log(f"  HINT {m['hint_id']} (turn {m['turn_index']}): {m['text']!r} {m.get('catalog_ids') or ''}")
        elif t == "audio_start":
            self.finish_audio()  # a new stream replaces the old one
            self.audio_id, self.awaiting_first = m["hint_id"], True
        elif t == "audio_end":
            if m.get("hint_id") == self.audio_id:
                self.finish_audio()
        elif t == "latency":
            row = m["row"]
            self.rows.append(row)
            self.log(f"  latency path={row.get('path')} early={row.get('early')} catalog_id={row.get('catalog_id')} "
                     f"hint_count={row.get('hint_count')} classify_calls={row.get('classify_calls')} "
                     + " ".join(f"{k.replace('_ms', '')}={row.get(k)}" for k in STEPS))
        elif t == "error":
            self.errors.append(m.get("message", ""))
            self.log(f"ERROR from server: {m.get('message')}")
            self.listening.set()  # stop waiting; main() skips streaming if the session never started
        else:
            self.log(f"(unknown message {t})")


async def send_audio(ws, s: Session, pcm: bytes):
    frames = [pcm[i:i + FRAME_BYTES] for i in range(0, len(pcm), FRAME_BYTES)]
    frames[-1] = frames[-1].ljust(FRAME_BYTES, b"\x00")
    frames += [b"\x00" * FRAME_BYTES] * int(TAIL_S / FRAME_S)
    s.log(f"streaming {len(frames) * FRAME_S:.1f} s of audio in real time ...")
    start = time.perf_counter()
    for i, f in enumerate(frames):
        # Absolute schedule so small delays do not add up.
        delay = start + i * FRAME_S - time.perf_counter()
        if delay > 0:
            await asyncio.sleep(delay)
        await ws.send(f)
    s.log("audio done")


def report(s: Session, timing: list[dict], speak_briefing: bool, fast_hints: bool):
    for g in GROUPS:
        rows = [r for r in s.rows if group(r) == g]
        print(f"\n=== Latency, path {g} ({len(rows)} rows with a hint) ===")
        if not rows:
            continue
        print(f"{'step':22} {'median':>8} {'min':>8} {'max':>8}  n")
        for k in STEPS:
            vals = [r[k] for r in rows if isinstance(r.get(k), (int, float))]
            if vals:
                print(f"{k:22} {statistics.median(vals):8.0f} {min(vals):8.0f} {max(vals):8.0f}  {len(vals)}")
            else:
                print(f"{k:22} {'-':>8}")

    cat = [r["speech_end_to_audio_ms"] for r in s.rows if r.get("path") == "catalog" and isinstance(r.get("speech_end_to_audio_ms"), (int, float))]
    mode = f"fast hints {'on' if fast_hints else 'off'}, speak briefing {'on' if speak_briefing else 'off'}"
    print(f"\n=== Catalog hints ({mode}): speech_end_to_audio_ms "
          + (f"median {statistics.median(cat):.0f}, min {min(cat)}, max {max(cat)}, n {len(cat)}" if cat else "no rows") + " ===")
    calls = [r["classify_calls"] for r in s.rows if isinstance(r.get("classify_calls"), int)]
    if calls:
        print(f"classify calls per turn with a hint: median {statistics.median(calls):.0f}, max {max(calls)}, total {sum(calls)} "
              "(see the server console for turns without a hint)")

    # Flux may split or merge turns, so map each received turn to the script line it overlaps most.
    groups: dict[int, list[int]] = {i: [] for i in range(len(SCRIPT))}
    for ti, turn in sorted(s.turns.items()):
        w = set(words(turn["text"]))
        if not w:
            continue
        scores = [len(w & set(words(line[1]))) / len(w) for line in SCRIPT]
        best = max(range(len(SCRIPT)), key=lambda i: scores[i])
        if scores[best] >= 0.5:
            groups[best].append(ti)
    hinted = {h["turn_index"] for h in s.hints.values()}
    paths = {r["turn_index"]: r.get("path") for r in s.rows}

    def containing(i: int) -> list[int]:  # turns that hold most words of line i, also when merged with another line
        lw = set(words(SCRIPT[i][1]))
        return [ti for ti, t in sorted(s.turns.items()) if len(lw & set(words(t["text"]))) >= 0.6 * len(lw)]

    def merged(i: int) -> bool:  # only around a line with a short "gap", where the merge is provoked
        pair = [j for j in (i - 1, i + 1) if 0 <= j < len(SCRIPT) and "gap" in opts(SCRIPT[min(i, j)])]
        return any(set(containing(i)) & set(containing(j)) for j in pair)

    print(f"\n=== Checks (lenient: reported, not asserted), {mode} ===")
    passed = total = 0
    for i, (speaker, text, want, *_) in enumerate(SCRIPT):
        tis = groups[i]
        ids = opts(SCRIPT[i]).get("ids")
        if ids or merged(i):  # judged on all turns that hold the line: split, merged or whole
            tis = sorted(set(groups[i]) | set(containing(i)))
            got = sorted({x for t in tis for x in s.ids.get(t, [])})
            roles = [s.turns[t].get("role") for t in tis]
            n_hints = sum(s.count.get(t, 0) for t in tis)
            if speaker == "patient":
                print(f"{'INFO':4}  {i:2} {speaker:7} turns {tis} {'MERGED with the next doctor line' if merged(i) else ''} roles {roles}: {text[:45]}")
                continue
            ok_ids = set(ids or []) <= set(got)
            ok_role = "doctor" in roles
            passed += ok_ids + ok_role
            total += 2
            print(f"{'PASS' if ok_ids and ok_role else 'FAIL'}  {i:2} {speaker:7} turns {tis}{' (merged)' if merged(i) else ''} roles {roles} "
                  f"hinted {got} (want {ids}), {n_hints} hint message(s): {text[:45]}")
            continue
        want_path = ("catalog" if speak_briefing else None) if want == "briefing" else want
        want_note = want == "briefing" and not speak_briefing
        n_checks = (3 if want_path else 2) + want_note  # role, spoken hint yes/no, the path when wanted, the screen note when wanted
        if not tis:
            print(f"MISS  {i:2} {speaker:7} no matching turn received: {text[:50]}")
            total += n_checks
            continue
        roles = [s.turns[t].get("role") for t in tis]
        role_ok = all(r == speaker for r in roles)
        got_hint = any(t in hinted for t in tis)
        hint_ok = got_hint == bool(want_path)
        got_paths = [paths.get(t) for t in tis if t in hinted]
        path_ok = want_path in got_paths if want_path else True
        note_ok = any(t in s.notes for t in tis) if want_note else True
        passed += role_ok + hint_ok + (path_ok if want_path else 0) + (note_ok if want_note else 0)
        total += n_checks
        path_note = f" path {got_paths or '-'} (want {want_path})" if want_path else ""
        path_note += f" screen note {'yes' if note_ok else 'no'} (want yes)" if want_note else ""
        print(f"{'PASS' if role_ok and hint_ok and path_ok and note_ok else 'FAIL'}  {i:2} {speaker:7} turns {tis} roles {roles} "
              f"spoken {'yes' if got_hint else 'no'} (want {'yes' if want_path else 'no'}){path_note}: {text[:45]}")
    sent = sorted(s.hints.values(), key=lambda h: h["at"])
    dupes = [b["text"] for a, b in zip(sent, sent[1:]) if a["text"] == b["text"] and b["at"] - a["at"] < DUPLICATE_WINDOW_S]
    print(f"{'PASS' if not dupes else 'FAIL'}  no cue sent twice within {DUPLICATE_WINDOW_S:.0f} s{f': {dupes}' if dupes else ''}")
    print(f"\n{passed}/{total} checks passed, {len(s.turns)} turns received for {len(SCRIPT)} script lines, "
          f"{len(s.hints)} spoken hints, {len(s.notes)} screen notes, {len(s.errors)} server errors.")
    print("Script line end times in the audio (s): " + ", ".join(f"{t['i']}:{t['end_s']}" for t in timing))


async def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", default="ws://localhost:8000/ws")
    ap.add_argument("--speak-briefing", action="store_true", help="turn on 'speak briefing hints too' for this session")
    ap.add_argument("--fast-hints", action="store_true", help="turn on 'fast hints' for this session")
    args = ap.parse_args()

    wav_path, timing = build_wav()
    pcm = read_pcm(wav_path)
    print(f"Test audio: {wav_path.relative_to(HERE)} ({len(pcm) / 2 / RATE_IN:.1f} s)")

    s = Session()
    try:
        async with connect(args.url, max_size=None) as ws:
            recv = asyncio.create_task(s.receive(ws))
            await ws.send(json.dumps({"type": "start", "speak_briefing": args.speak_briefing, "fast_hints": args.fast_hints}))
            try:
                # The first start after a server launch may prepare the catalog audio for a while.
                await asyncio.wait_for(s.listening.wait(), 120)
            except asyncio.TimeoutError:
                s.log("no status 'listening' after 120 s, streaming anyway")
                s.started = True
            if s.started:
                await send_audio(ws, s, pcm)
                # Give the last hints time to finish their audio and latency rows.
                deadline = time.perf_counter() + 10
                while time.perf_counter() < deadline and len({r["turn_index"] for r in s.rows}) < len({h["turn_index"] for h in s.hints.values()}):
                    await asyncio.sleep(0.2)
            await ws.send(json.dumps({"type": "stop"}))
            await asyncio.sleep(1.0)
            recv.cancel()
    except ConnectionClosed as e:
        s.log(f"server closed the connection: {e}")
    except OSError as e:
        sys.exit(f"Cannot connect to {args.url}: {e}. Is the server running (.venv/bin/python server.py)?")
    s.finish_audio()

    report(s, timing, args.speak_briefing, args.fast_hints)
    if s.errors:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
