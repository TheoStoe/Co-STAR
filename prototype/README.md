# Live patient hints (prototype)

Two medical students practise a patient conversation in English; one laptop microphone hears both.
When the doctor asks something the patient briefing does not cover, a short in-character line
appears on the page and is spoken into the patient actor's earbud. We measure the latency.

## Install and run

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # then fill in the three keys
.venv/bin/python server.py
```

If pip says the ssl module is not available, make the venv with another Python (e.g. `python3.13`).

## Use

1. Open http://localhost:8000 in Chrome.
2. macOS sound output: AirPods. Sound input: the MacBook microphone, NOT the AirPods microphone
   (that switches the AirPods to low-quality headset mode).
3. Click Start. The doctor greets first. The patient actor reads the briefing on the page.

## Tests

- `.venv/bin/python test_feed.py` (server running; `--url` for another one): builds a two-voice
  conversation with `say` + `ffmpeg` in `test_audio/`, streams it like the page, saves hint audio as
  `test_audio/hint_<id>.wav`, prints roles, hints, latency medians and a pass/fail list.
  `--speak-briefing` and `--fast-hints` turn the two page toggles on for that run. The script has a line with
  two questions in one breath and a patient answer the doctor follows after only 150 ms (Flux merges them).
- `.venv/bin/python catalog.py`: makes or loads the catalog audio, then runs the classifier on a list
  of scripted turns and prints expected and chosen entry, confidence and ms. Needs `DEEPGRAM_API_KEY`
  and `OPENAI_API_KEY`.
- `.venv/bin/python hints.py`: 6 scripted Claude calls; prints role, hint, ms to first token,
  ms total, input and cache read tokens. Needs only `ANTHROPIC_API_KEY`.

## Classifier variant

`catalog.py` holds 50 doctor questions we can expect in a chest-pain and general history taking. Each
entry has `show` (screen text, 1 to 3 short "Label: value" lines, digits), `say` (2 to 5 spoken key words,
with prepared audio made once with Aura-2, cached in `audio_cache/`) and `in_briefing`.

Per-question classification: while the doctor is still talking, Flux sends interim transcripts (about every
170 ms, punctuated). The server splits each into sentences and starts the classifier (OpenAI Decisions API,
`gpt-6-luna`, key `OPENAI_API_KEY`) at once for every new sentence ending in "?", with the finished turns and the
earlier part of the current turn as context. At `EagerEndOfTurn` and `EndOfTurn` the rest after the last "?" is
classified too (Flux sometimes drops the "?"); a turn without "?" is classified whole. Sentences are keyed by their
normalised text, so a sentence Flux revises away is cancelled (a finished result is kept in case it comes back);
at most 4 calls per turn run at once. At `EndOfTurn` the results of the sentences in the final transcript are
collected; only if none hit the catalog does Claude Haiku run (started at `EndOfTurn` unless a hit is already known).

- Catalog hit: the Haiku call is cancelled, `show` goes to the page and the stored `say` audio to the
  earbud at once. No LLM text, no live speech. Entries the briefing already answers (`in_briefing`) go
  to the screen only, without audio. The turn is labelled doctor, also when Flux merged a patient answer into it.
- Two questions in one turn ("Do you have any allergies? When did you last eat something?"): both hits become
  ONE hint: the screen shows both `show` texts as blocks in spoken order, the earbud gets both stored clips with
  250 ms between them. A briefing part stays screen-only ("partly spoken"). Limit: Flux writes "...allergies? And
  when did you..." as one sentence ("allergies, and when...?"), which gets only one entry.
- "Fast hints" (checkbox in the page header, default off, remembered in the browser, `fast_hints` in `start`
  and `config`): a sentence whose classify returns a hit with confidence >= 0.9 while it is still in the latest
  transcript goes out at once, before `EndOfTurn`; a second question later in the turn gets its own hint the same
  way (its audio plays after the first). Hits below 0.9 or still running go out at `EndOfTurn`; nothing is sent
  twice. A fast hint cannot be taken back if Flux later revises the sentence, and it can start playing while the
  doctor is still talking.
- "Speak briefing hints too" (checkbox in the page header, for testing, default off, remembered in the
  browser): briefing entries are spoken too (stored audio), and Haiku cues for briefing facts are spoken
  live. Sent in `start` and as `{"type":"config","speak_briefing":bool,"fast_hints":bool}` whenever a toggle changes.
- The `hint` message carries `text` (the screen text, may contain line breaks; a blank line separates the
  questions of a combined hint), `spoken` (true: at least part of the cue went to the earbud; false: screen only),
  `catalog_ids` and `parts_spoken` (one flag per question). The page shows "Label: value" lines with a small
  label and a big value, plus a "spoken", "partly spoken" or "screen only" tag.
- No hit, low confidence or a classifier error: Haiku and live Aura-2 as before.
- Without `OPENAI_API_KEY` the page shows one error and every hint comes from Haiku.
- The first Start after a server launch shows "preparing audio…" while the catalog audio loads
  (a few seconds, only when clips are missing).
- Haiku also gets all prepared answers as invented facts, so it stays consistent with the catalog.
- Duplicate guard: a cue with the same spoken words as the previous cue, sent less than 10 s ago, is not sent again
  (seen live when one question was split into two turns). The row says `"suppressed": true`.
- Live Aura-2 speaks at `catalog.TTS_SPEED`, the same pace as the stored clips.

Haiku writes numbers as digits ("4-5 times", "7/10"); live speech says "7/10" as "7 out of 10".

## Latency columns

All in ms from t0 = when the server received Flux `EndOfTurn`. Rows go to `logs/latency.jsonl`, one per turn,
with the times of the turn's FIRST spoken hint. For a fast hint the note and audio times are negative: the cue
went out before Flux confirmed the turn end.

- `speech_end_to_audio_ms`: what the doctor feels, last word to cue playing (`flux_eot_delay_ms + playback_start_ms`).
- `early`: the first hint was a fast hint, sent before `EndOfTurn`; `suppressed`: a cue of this turn was a duplicate, not sent.
- `hint_count`: hint messages sent for this turn (spoken and screen-only; 2 when fast hints split two questions).
- `classify_calls`: classifier calls started for this turn (cost); `parts`: each classified sentence with
  choice, confidence, call ms and start/done ms relative to t0.
- `fast_hints`: the toggle at the time of the row.
- `eager_lead_ms`: how long before `EndOfTurn` the last `EagerEndOfTurn` came (null without one).
- `flux_eot_delay_ms`: how long Flux took to decide the turn ended (audio sent minus end of last word).
- `llm_first_token_ms`: first text token from Claude Haiku 5.5.
- `hint_text_sent_ms`: hint text sent to the page.
- `tts_first_byte_ms`: first audio bytes back from Deepgram Aura-2.
- `playback_start_ms`: audio forwarded to the page plus `client_delay_ms` (when the page starts playing).
- `client_delay_ms`: page side, from `audio_start` arriving to the first sample playing.
- `output_latency_ms`: what the browser reports as output latency (AirPods), logged separately, not added.
- `llm_input_tokens` / `llm_cache_read_tokens`: uncached and cached prompt tokens of the Claude call.
- `path`: `catalog` (prepared answer) or `llm` (Haiku), on every row; the page shows early cues as `catalog early`.
- `hint`: the spoken words (`say` or the Haiku cue), null when nothing was spoken; `shown`: the screen text;
  `screen_note`: the screen text of a screen-only hint.
- `classifier_ms`: when the classifier results for the first hint were usable after t0: at `EndOfTurn` all
  parts must be in (0 if they were ready before), for a fast hint the (negative) time its sentence's result came;
  `classifier_call_ms`: how long the classifier call itself took (the longest of the parts in the first hint).
- `catalog_id`, `classifier_confidence`: the hit entries in spoken order joined with "+", and the lowest hit confidence.
- On the catalog path `llm_first_token_ms` is null and `tts_first_byte_ms` is when the stored audio
  started to go out.

## Pipeline

```mermaid
sequenceDiagram
    autonumber
    participant P as Page (Chrome)
    participant S as server.py
    participant F as Deepgram Flux
    participant C as OpenAI classifier
    participant H as Claude Haiku 5.5
    participant A as Deepgram Aura-2
    P->>S: microphone audio, 16 kHz PCM, 80 ms frames
    S->>F: audio stream
    F-->>S: interim transcripts (Update, EagerEndOfTurn)
    S->>C: each new sentence ending in "?", with recent turns (one call per sentence)
    C-->>S: catalog entry or other, with confidence
    opt Fast hints on and confidence >= 0.9
        S-->>P: hint text, stored audio (before EndOfTurn)
    end
    F-->>S: EndOfTurn with transcript (t0)
    opt no catalog hit known yet
        S->>H: transcript and invented facts, streamed call
    end
    S->>S: wait for the classify calls of the final sentences
    alt catalog hit
        S--xH: cancel the Haiku call
        S-->>P: role and stored hint text
        S-->>P: audio_start, stored audio chunks, audio_end
    else no hit
        H-->>S: role line, hint or NO_HINT
        S-->>P: role and hint text (note on the page)
        S->>A: Speak hint, then Flush
        A-->>S: 24 kHz PCM audio
        S-->>P: audio_start, audio chunks, audio_end
    end
    P-->>S: playback_started
    S-->>P: latency row
```
