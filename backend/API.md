# Co-Star backend contract

The iOS app and the backend are built against this file. Change it first, then the code.

## Tester access

All `/v1` HTTP requests and WebSocket handshakes require `Authorization: Basic <base64(UTF-8("tester:" + password))>` over HTTPS/WSS. The shared password is configured only as `COSTAR_TEST_PASSWORD` in the server environment. Device IDs still identify the phone; they do not grant access.

`GET /v1/auth` validates the password and returns `{"ok":true}`. Invalid or missing credentials return HTTP 401, repeated failures return 429 with `Retry-After`, and a missing server password fails closed with 503. WebSocket authentication is checked before accepting the connection. API docs require the same access. The landing page, `/health`, and fictional static portraits remain public.

The iOS app asks for the password, verifies it, then saves it in device-only Keychain storage per backend origin. On later launches it validates saved access automatically. A rejected password returns to the prompt; connection failures retain saved access for a retry. No password is embedded in the app or put in URL query parameters.

## 1. Overview

- One Python service (FastAPI, uvicorn, SQLite), started with `backend/.venv/bin/python -m app` on `0.0.0.0:8100`.
- Keys come from `backend/.env` (same names as `prototype/.env.example`).
- No accounts. Every phone sends its own random id: header `X-Device-ID` on REST, query `device` on the WebSocket.
- JSON keys are camelCase and match the Swift models in `ios/CoStar/Models` field by field.
- The doctor's phone is the only microphone, in every session, in the role-play and in the debrief. It lies between the two students and hears both.
- The patient's phone never records. It stays with the patient, shows the cues and plays them over the AirPods.
- "Recording phone" below always means the doctor phone.

## 2. Session life

Phases: `waiting` -> `live` -> `debrief` -> `finished`.

| Step | Who | Call |
|---|---|---|
| Patient student opens "show code" | patient phone | `POST /v1/sessions` with `role=patient`, then opens the WebSocket |
| Doctor student scans or types the code | doctor phone | `POST /v1/sessions/join`, then opens the WebSocket |
| Doctor alone with the AI patient | doctor phone | `POST /v1/sessions` with `role=doctor, partner=ai`, then opens the WebSocket |
| The recording phone's live screen appears | recording phone | `start_live`, then microphone audio |
| Either student taps End | any phone | `end_live`; both phones get phase `debrief` |
| Either student taps Done | any phone | `end_debrief`; both phones get phase `finished` |
| Feedback screen | any phone | `GET /v1/sessions/{id}/feedback` until 200 |

## 3. REST

All under `/v1`. Errors: `{"detail": "..."}` with 404 (unknown), 409 (conflict), 422 (bad input).

- `GET /health` -> `{"ok": true}`
- `GET /v1/cases/next` -> `PatientCase` (default).
- `GET /v1/cases` -> `[PatientCase]`, selectable practice personas.
- `GET /static/personas/{filename}` -> generated Renaissance painting; `portraitPath` is relative to the backend origin.
- `POST /v1/sessions` body `{"role": "patient"|"doctor", "partner": "partner"|"ai", "caseId": "..."}`
  -> `{"sessionId": "...", "code": "482913" | null, "case": PatientCase}`.
  `role=patient` makes a partner session with a 6-digit code. `role=doctor, partner=ai` makes an AI session, `code` is null.
- `POST /v1/sessions/join` body `{"code": "482913"}` -> `{"sessionId": "...", "case": PatientCase}`.
  404 unknown or finished code, 409 another doctor phone already joined. Joining twice from the same device is fine.
- `GET /v1/sessions/{id}/debrief-topics` -> `[DebriefTopic]`
- `GET /v1/sessions/{id}/feedback` -> 200 `Feedback`, or 202 `{"status": "scoring"}` while the score is being made, or 404.
- `GET /v1/sessions` -> `[SessionSummary]`, finished sessions of this device plus the demo history, newest first.
- `GET /v1/overview` -> `Overview`, computed from the same sessions.

Shapes (same as the Swift structs, enums as their raw values):

```
PatientCase   {id,name,age,initials,portraitPath|null,painSpot:{x,y}|null,caseType,lengthMinutes,chiefComplaint,keyFacts[],playAs,
               background[{label,value}],howToAct[{behaviour,trait|null,level|null,isHidden}],
               reasonForVisit,painFacts[{label,value}],painLocation,profileTags[],liveCues[{topic,keyword}]}
DebriefTopic  {id,name,category,isDone}
Feedback      {sessionID,patientCase:PatientCase,checklist[{name,status,finding|null,studentAnswer|null,tip|null}],
               communication[{category,score,good,bad,quote|null}],summary,strength,nextTime,
               changeSinceLast,sources[{area,basis}],transcript[{id,speaker,seconds,text}]}
SessionSummary{id,patientName,patientAge,portraitPath|null,role,subtitle,isSubtitleHighlighted,points,dateLabel}
Overview      {lastScore,maxScore,streakDays,periods[{kind,deltas[{category,from,to,max}]}],
               dailyPractice[{date:"YYYY-MM-DD",sessions}]}
```

`portraitPath` is a backend-relative static image path. `painSpot` uses coordinates in the body diagram’s 200 × 500 viewBox; null means no pain marker. Both fields are optional for compatibility with earlier case payloads.

`category`: history, empathy, structure, verbal, nonVerbal. `speaker`: doctor, patient (role-play turns only, `seconds` since `start_live`). `status`: ok, missed, skipped. `kind`: twoWeeks, sixMonths.
Display strings come ready from the backend, quotes included (`“…”`).

## 4. WebSocket

`GET /v1/sessions/{id}/ws?device=<id>&role=patient|doctor`. One socket per phone for the whole session; a phone may reconnect.

Phone -> backend:

| Message | From | Meaning |
|---|---|---|
| `{"type":"start_live"}` | recording phone | The role-play starts. Phase becomes `live`. |
| binary frame | recording phone | Microphone audio: 16 kHz, mono, 16-bit little endian PCM, about 80 ms per frame. Sent in `live` and `debrief`. Binary frames from the other phone are ignored. |
| `{"type":"end_live"}` | any | Phase becomes `debrief`. |
| `{"type":"topic","id":"missed","isDone":true}` | any | A student ticked a debrief topic by hand. |
| `{"type":"end_debrief"}` | any | Phase becomes `finished`. |
| `{"type":"playback_started","audioId":7}` | any | The phone started to play this audio (latency log). |

Backend -> phone:

| Message | To | Meaning |
|---|---|---|
| `{"type":"state","phase":"waiting","peerJoined":false,"liveSeconds":0}` | all | Sent on connect and on every change. `peerJoined`: the other phone is connected (always true in an AI session). `liveSeconds`: seconds since `start_live`, for a phone that reconnects. |
| `{"type":"cue","id":3,"topic":"Smoking","keyword":"A few times a week","spoken":true}` | patient | A live cue. `keyword` has at most 5 words. `spoken` false: screen only, no audio follows. |
| `{"type":"role_score","score":74}` | patient | Partner sessions: how well the patient student plays the role so far, 0 (red) to 100 (green). Sent after each patient turn; the value is the average of all ratings so far, so it moves slowly. A patient phone that reconnects in `live` gets the latest value. |
| `{"type":"audio_start","audioId":7,"kind":"cue"|"patient_voice","sampleRate":24000}` | see below | Then binary frames (24 kHz, mono, 16-bit PCM), then `audio_end`. |
| binary frame | | Audio of the open `audioId`. |
| `{"type":"audio_end","audioId":7}` | | |
| `{"type":"audio_clear"}` | doctor | Stop all AI patient audio now (the doctor started to speak). |
| `{"type":"speaking","active":true}` | doctor | The AI patient is speaking or stopped. |
| `{"type":"turn","id":4,"speaker":"patient","seconds":73,"text":"..."}` | doctor | A role-play turn for the live transcript, same shape as a `Feedback` transcript entry. Sent when a turn is stored and again with the same `id` when its role is set or corrected (the phone replaces it; later turns may follow, since their fallback speaker can change). A turn without a role yet takes the other speaker than the turn before (doctor first), as in `GET feedback`. Only in `live`; a doctor phone that (re)connects in `live` gets all turns so far. |
| `{"type":"topic","id":"missed","isDone":true}` | all | A debrief topic was ticked (by the listener or by the other phone). |
| `{"type":"error","message":"..."}` | all | Shown nowhere yet, logged by the app. |

Audio routing: `kind=cue` goes to the patient phone only (earbud). `kind=patient_voice` goes to the doctor phone only (AI session).

## 5. What the backend does per phase

- `live`, partner session: microphone -> Deepgram Flux -> catalog classifier (OpenAI) or LLM hint (Cerebras, else Claude Haiku) -> `cue` + stored or live Aura-2 audio. Same pipeline as `prototype/server.py`.
- `live`, AI session: microphone -> Deepgram Flux -> at end of the doctor's turn an LLM answers as the patient (streamed, in character, short) -> Aura-2 -> `patient_voice` audio. The doctor speaking stops the audio.
- `debrief`: microphone -> Deepgram Flux -> an LLM checks after each turn which open topics are now covered -> `topic`.
- Every finished turn of both phases is stored with its role and time.
- Scoring: starts in the background at `end_live` (checklist and communication from the role-play transcript). At `end_debrief` a second, short pass adds the students' own reasons from the debrief (`studentAnswer`, and `missed` -> `skipped` when the reason is fair). Then the feedback is stored and `GET feedback` returns 200.
- Rubric scoring (`COSTAR_SCORING=rubric`, default `legacy`): pass 1 scores the 32-point rubric of `evaluation_criteria/` with `app/rubric_scoring.py`, 1 or 0 per item. The `Feedback` shape stays the same. `checklist` holds the History items that apply to the case (a red flag is named `Red flag: …` and never becomes `skipped`). The `empathy`, `structure` and `verbal` scores are `1 + round(4 × points met ÷ points that apply)`. `nonVerbal` stays Claude's 1 to 5 rating from the audio, at most 3 when the doctor interrupted (N01). `sources` has three entries. An extra field `rubric` holds the raw points `{itemID: 1 | 0 | null}`; the app ignores it. The sensitivity test runs the same scorer: `--scorer app.rubric_scoring:score`.

## 6. Code layout and owners

```
backend/
  app/
    __main__.py, main.py     core   FastAPI app, includes the voice router
    config.py                core   env keys (re-read .env like the prototype), paths, model names
    store.py                 core   SQLite, the only module that touches the database
    rest.py                  core   everything in section 3
    scoring.py               core   Claude scoring, feedback
    overview.py              core   overview, session list, demo history
    cases/                   voice  the cases: app data, briefing, catalog, checklist
    voice/                   voice  rooms, the WebSocket of section 4, Flux, cues, AI patient, debrief listener
  tests/                     both   test_core_*.py (core), test_voice_*.py (voice)
```

Seams between core and voice (exact names):

```python
# app/cases/__init__.py   (voice owns)
@dataclass(frozen=True)
class Case:
    id: str
    public: dict              # the PatientCase JSON of section 3
    briefing: str             # full text for the LLMs
    checklist: list[str]      # history checklist item names for scoring, in order
    debrief_topics: list[dict]  # [{id,name,category}]
    rubric: dict              # rubric scoring: {"lines": {"H09": [...], "H10": [...], "H16": [...]}, "notApplicable": {point: reason}}
DEFAULT_CASE_ID: str
def get_case(case_id: str) -> Case      # KeyError if unknown

# app/store.py            (core owns; all functions are sync and fast, SQLite in WAL mode)
@dataclass
class SessionRow: id, code, case_id, mode ("partner"|"ai"), phase, patient_device, doctor_device,
                  created_at, live_started_at, live_ended_at, finished_at   # times: UTC ISO strings or None
def get_session(session_id) -> SessionRow | None
def set_phase(session_id, phase) -> None        # also stamps live_started_at / live_ended_at / finished_at
def add_turn(session_id, phase, index, role, text, at_seconds) -> None   # role: "doctor"|"patient"|None
def set_turn_role(session_id, phase, index, role) -> None
def get_turns(session_id, phase) -> list[dict]  # [{index,role,text,atSeconds}]
def add_cue(session_id, turn_index, topic, keyword, spoken) -> None
def get_topics(session_id) -> list[dict]        # [{id,name,category,isDone}]
def set_topic_done(session_id, topic_id, done) -> None

# app/scoring.py          (core owns; voice calls these on the phase change, they return at once)
def on_live_ended(session_id) -> None           # starts the background scoring task
def on_debrief_ended(session_id) -> None        # starts the final pass

# app/voice/__init__.py   (voice owns)
router: fastapi.APIRouter                       # the WebSocket route; main.py includes it
```
