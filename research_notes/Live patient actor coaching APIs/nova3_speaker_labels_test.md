# Speaker labels with Deepgram Nova-3: our own test (28 Nov 2026)

Question: can the backend tell the doctor and the patient apart by voice, so the cue pipeline no longer has to guess the role? And how much later would the cue come?

Answer: no. In a real run on our phones, Nova-3 heard only one voice and was about 3 times slower than Flux at ending a turn. We stay on Flux, and the classifier and LLM keep guessing the role.

## 1. Setup

- One microphone: the doctor phone, lying between the two students (since commit cec1e8e).
- Today: Deepgram Flux (`flux-general-en`, `eot_threshold=0.6`, `eager_eot_threshold=0.4`). Flux ends a turn on meaning, not on silence.
- Tested: Deepgram Nova-3 streaming (`/v1/listen`, `model=nova-3`, `diarize=true`, `interim_results=true`, `endpointing=300` or `500`, `utterance_end_ms=1000`). Nova-3 ends a turn after a silence ("endpointing"). Its fallback, "UtteranceEnd", comes at least 1000 ms after the last word.
- Turn-end delay below means: from the real end of speech to the turn-end signal. The latency log calls this `flux_eot_delay_ms`.

## 2. Test 1: Does Flux return speaker labels?

No. Deepgram refuses the connection with HTTP 400 "Unknown query parameters: diarize". The same happens with `diarize_model=v1`. Flux messages contain only words, times and confidence. So speaker labels need Nova-3, and Nova-3 means losing Flux's turn detection.

## 3. Test 2: Flux and Nova-3 side by side, computer voices

Same audio streamed in real time to all streams at once: the 21-line partner role-play from `backend/tests/voice_e2e.py`, spoken by two macOS voices (one male, one female), 1.2 s of perfect silence between lines, 85 s in total.

| Turn-end signal | Median | p90 | Lines cut in two |
|---|---|---|---|
| Flux EagerEndOfTurn (early guess) | 42 ms | 717 ms | 8 |
| Flux EndOfTurn (used today) | 564 ms | 1028 ms | 2 |
| Nova-3 speech_final, endpointing 300 | 662 ms | 783 ms | 0 |
| Nova-3 speech_final, endpointing 500 | 866 ms | 905 ms | 0 |
| Nova-3 UtteranceEnd, 1000 ms | 1592 ms | 1677 ms | 0 |

Speaker labels: 165 of 165 words had the right role, and every line had one label.

This test is too easy. Two very different computer voices and perfect silence do not sound like two students in a room.

## 4. Test 3: The Nova-3 option in the app, on the phones

For this test we built a Flux / Nova-3 choice for the doctor phone (commit 7e05f9d, never pushed, removed again). With Nova-3, the backend gave turn 0 the doctor role, took the speaker number of turn 0 as the doctor, and treated any other number as the patient. It also started a new turn when the speaker number changed.

The full role-play through the backend with computer voices passed all 27 checks of `voice_e2e.py`. All 10 patient turns got their role from the voice and cost no LLM call.

Ron and Theo then ran it on their phones:

| Session | Turns | Turn end, median | p90 | Roles |
|---|---|---|---|---|
| Flux, phones (earlier the same day) | 26 | 480 ms | 720 ms | 15 doctor, 11 patient |
| Nova-3, computer voices | 21 | 760 ms | 910 ms | 11 doctor, 10 patient |
| Nova-3, phones | 7 | 1480 ms | 1800 ms | 7 doctor, 0 patient |

What went wrong on the phones:

1. One voice only: Nova-3 gave every word speaker number 0. So every turn became the doctor.
2. Merged turns: with no second speaker number, nothing split the turns. Turn 0 held both "What brings you in today?" and "Hey, doctor. Thanks for having me."
3. Slower: most turn ends took 1350 to 2660 ms. A real room seems to rarely give 300 ms of silence, so turns ended on the 1000 ms UtteranceEnd fallback instead. This is our reading of the numbers, not something Deepgram reported.

A Flux run right after was good again.

## 5. Decision

- We stay on Flux. The Nova-3 choice was removed before it reached main.
- Reason: Nova-3 failed at both goals, roles by voice and speed. Neither failure looks like it can be fixed through our settings.
- The phone run had only 7 turns. But both failures come from how Nova-3 works: speaker labels from one far-away microphone, and a turn end that waits for silence.

## 6. If we try again

1. Try another service only if it labels speakers and ends turns on meaning, not on silence. Section 1 of `streaming_stt_diarization.md` lists the candidates.
2. Test with two real people on the doctor phone first, not with computer voices.
3. The removed code (a Nova-3 stream that sends turns in Flux's shape, the speaker-to-role rule, the doctor-phone menu) is in commit 7e05f9d. Git keeps that commit only for a few weeks, because no branch points to it.
4. The test scripts are only in a temporary folder that gets cleared, so they are not in the repo. Section 1 lists every setting needed to rebuild them.
