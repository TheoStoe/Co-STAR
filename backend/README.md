# Co-Star backend

One Python service for the Co-Star iOS app: pairing, live cues, the AI patient, the debrief listener and scoring.
FastAPI + uvicorn + SQLite. The contract with the app is [API.md](API.md).

## Install

```sh
cd backend
/usr/local/bin/python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # then fill in the keys
```

Keys in `.env`: `DEEPGRAM_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `CEREBRAS_API_KEY` (optional).
They are re-read on use, so a key added later works without a restart.

## Run

```sh
cd backend
.venv/bin/python -m app        # http://0.0.0.0:8100, check with: curl localhost:8100/health
```

Settings (environment variables, all optional):

| Variable | Default | Meaning |
|---|---|---|
| `COSTAR_PORT` / `COSTAR_HOST` | `8100` / `0.0.0.0` | where uvicorn listens |
| `COSTAR_DB` | `backend/costar.db` | SQLite file, created on first use |
| `COSTAR_DEMO_HISTORY` | `1` | `0` turns off the demo history on the Overview |
| `COSTAR_SCORING_MODEL` | `claude-opus-5-5` | scoring pass 1 (role-play) |
| `COSTAR_DEBRIEF_SCORING_MODEL` | `claude-haiku-5-5` | scoring pass 2 (debrief reasons) |

## Test

```sh
cd backend
.venv/bin/python -m pytest              # all tests; the core tests mock Claude
.venv/bin/python -m pytest tests/test_core_*.py
```

## Parts

```mermaid
flowchart LR
    phone["iPhone app<br>(patient and doctor)"]
    subgraph backend["backend/app"]
        rest["rest.py<br>REST /v1"]
        voice["voice/<br>WebSocket, Flux, cues,<br>AI patient, debrief listener"]
        cases["cases/<br>case data, briefing,<br>checklist, topics"]
        scoring["scoring.py<br>pass 1 at end_live<br>pass 2 at end_debrief"]
        overview["overview.py<br>session list, Overview,<br>demo history"]
        store[("store.py<br>SQLite costar.db")]
    end
    deepgram["Deepgram<br>Flux STT, Aura-2 TTS"]
    llms["OpenAI / Cerebras / Claude<br>cues, AI patient"]
    claude["Claude<br>scoring"]

    phone -- "HTTP" --> rest
    phone <-- "WebSocket: audio, cues, state" --> voice
    rest --> store
    rest --> overview
    rest --> cases
    overview --> store
    voice --> store
    voice --> cases
    voice -- "phase change" --> scoring
    voice <--> deepgram
    voice <--> llms
    scoring --> claude
    scoring --> store
```

- `store.py` is the only module that touches the database (sessions, turns, cues, debrief topics, feedback).
- Scoring runs in the background. `GET /v1/sessions/{id}/feedback` answers 202 until the feedback is stored; a
  finished session without feedback (for example after a restart) gets its scoring started again by that call.
- Overview period deltas: per category, the average score of the sessions in the first third of the period
  (2 weeks or 6 months) against the latest session. With only the demo history, the SampleData numbers are returned
  as stored.
