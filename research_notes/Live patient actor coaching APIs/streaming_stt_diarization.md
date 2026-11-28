# Streaming speech-to-text with speaker identification (state: 28 Nov 2026)

Scope: live English doctor/patient role-play, two students in one room, low-latency partials + fast end-of-turn, labels "doctor"/"patient". Research done 28 Nov 2026 by web search and fetch of vendor docs. Note: the market moved fast in 2026. Several model names below (AssemblyAI-STT-3.7-Realtime, ElevenLabs Scribe v3 Live, OpenAI gpt-live-transcribe, Soniox stt-rt-v6, Voxtral realtime-3) are newer than most blog posts and benchmarks. Anything dated before ~June 2026 is marked "possibly out of date".

## 1. Which APIs support speaker diarization in STREAMING mode?

### Takeaway
As of Nov 2026, real streaming diarization is offered by AssemblyAI, Deepgram Nova-3 (not Flux), Speechmatics, Soniox, ElevenLabs (Scribe v3 Live only, since 10 Nov 2026), Mistral Voxtral Realtime, Azure ConversationTranscriber and AWS Transcribe (incl. Medical). It is NOT offered in streaming by OpenAI's live models, Google Chirp 3, ElevenLabs Scribe v2 Realtime or Apple SpeechAnalyzer. Gladia live diarization is unconfirmed.

### Cited Findings
**Supported in streaming**
- AssemblyAI: `speaker_labels=true` (+ optional `max_speakers` 1–10) on `assemblyai-stt-3-7-realtime` (recommended), `assemblyai-stt-3-7-realtime-agent`, `universal-3-6-pro`. Each `Turn` event has a `speaker_label`; final words carry `speaker` + `speaker_confidence`; non-final words never carry `speaker`. Status "beta". — [AssemblyAI docs](https://www.assemblyai.com/docs/streaming/diarization-and-multichannel.md)
- AssemblyAI streaming diarization went live 4 May 2026; a 17 Nov 2026 update moved it to STT-3.7-Realtime, where "each turn's speaker label is final when the turn ends, with no revision pass". — [AssemblyAI blog](https://www.assemblyai.com/blog/streaming-diarization-major-upgrade)
- Deepgram: streaming accepts `diarize_model=v1|latest` (latest = v1 for streaming; v2 is batch only) or deprecated `diarize=true`; streaming returns only `speaker` per word (no `speaker_confidence`). — [Deepgram diarization docs](https://developers.deepgram.com/docs/diarization)
- Deepgram Flux does NOT support diarization: Deepgram CLI 0.3.0 clears `--diarize` for Flux because "the model doesn't support it" (19 Aug 2026). — [Deepgram changelog](https://developers.deepgram.com/changelog/2026/8/19). Conflict: Inworld's STT router lists flux-general-en under diarization — [Inworld docs](https://dev.docs.inworld.ai/stt/speaker-diarization); treat Deepgram's own changelog as authoritative.
- Speechmatics: speaker diarization included on every real-time model (Melia 1, Oak 1 medical, Linden 1, Enhanced, Standard) at no extra charge. — [Speechmatics pricing](https://www.speechmatics.com/pricing)
- Speechmatics also supports real-time speaker IDENTIFICATION (enrol a voice, then match by name) — see section 4. — [Speechmatics docs](https://docs.speechmatics.com/speech-to-text/realtime/speaker-identification)
- Soniox: `enable_speaker_diarization=True` adds a `speaker` field to each token; up to 15 speakers per session; included in the $0.12/h price. — [Soniox RT docs](https://soniox.com/docs/stt/rt/real-time-transcription), [Soniox diarization page](https://soniox.com/speech-to-text/features/diarization)
- ElevenLabs: only `scribe_v3_live` accepts `diarize=true`; other models (incl. `scribe_v2_realtime`) get error "The 'diarize' parameter is only supported by scribe_v3_live" and the connection closes. — [ElevenLabs realtime diarization guide](https://elevenlabs.io/docs/eleven-api/guides/how-to/speech-to-text/realtime/diarization.md)
- Scribe v3 / v3 Live launched 10 Nov 2026; first ElevenLabs realtime model with diarization. — [ElevenLabs blog via search summary](https://elevenlabs.io/blog/scribe-v3); [letsdatascience](https://letsdatascience.com/news/elevenlabs-launches-scribe-v3-and-v3-live-speech-to-text-mod-82ce234a)
- Mistral Voxtral: realtime diarization supported with `diarize: true` in `session.update` on `voxtral-mini-transcribe-realtime-3`; emits `transcription.segment` events (a few words + `speaker_id`) instead of `transcription.text.delta`. Realtime diarization and turn detection CANNOT be combined (error). — [Mistral docs](https://docs.mistral.ai/studio/audio/speech-to-text/diarize-speakers). Conflict: an older Mistral page said realtime is not compatible with `diarize` — [Mistral news, Voxtral Transcribe 2](https://mistral.ai/news/voxtral-transcribe-2) (older; current docs page wins).
- Azure Speech: `ConversationTranscriber` does real-time diarization; intermediate (partial) results get speaker IDs only if `PropertyId.SpeechServiceResponse_DiarizeIntermediateResults="true"`, otherwise speaker is always "Unknown" on partials; early partials may still say Unknown. — [Microsoft Learn quickstart](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/get-started-stt-diarization)
- AWS Transcribe / Transcribe Medical streaming: speaker partitioning via `ShowSpeakerLabel`; works best for 2–5 speakers; Medical is US English only; speaker labels appear only once a segment is fully transcribed (none on partial results). — [AWS docs](https://docs.aws.amazon.com/transcribe/latest/dg/conversation-diarization-streaming-med.html)

**Not supported / unclear in streaming**
- OpenAI: realtime transcription guide lists `gpt-live-transcribe` (streaming) and `gpt-transcribe` (committed turns); `gpt-live-transcribe` "doesn't return speaker labels"; recommends file transcription or an app-level fallback. — [OpenAI realtime transcription guide](https://developers.openai.com/api/docs/guides/realtime-transcription.md)
- OpenAI `gpt-4o-transcribe-diarize`: model page says only in the Transcription API (batch); developers get "Your organization does not have access to this transcription model" in realtime sessions. — [OpenAI model page](https://developers.openai.com/api/docs/models/gpt-4o-transcribe-diarize), [OpenAI community thread](https://community.openai.com/t/how-to-enable-gpt-4o-transcribe-diarize-for-realtime-transcription/1373561)
- Google Chirp 3: diarization only in `BatchRecognize` (some pages also list `Recognize` for a few non-English languages); `StreamingRecognize` supports transcription without diarization. — [Google Cloud Chirp 3 docs](https://docs.cloud.google.com/speech-to-text/docs/models/chirp-3)
- Gladia live: the v2 live WebSocket schema shows no speaker field, only a `channel` field for multichannel audio. — [Gladia live WebSocket reference](https://docs.gladia.io/api-reference/v2/live/websocket.md). Speechmatics (competitor) claims Gladia has diarization only in batch and needs multichannel for live speaker separation — [Speechmatics comparison](https://www.speechmatics.com/how-we-compare/gladia-alternative).
- Apple SpeechAnalyzer / SpeechTranscriber (iOS/macOS 26): no native diarization; developers ask whether it comes in '27; workaround = third-party (e.g. FluidAudio) matched by time overlap, run as batch after recording (~23% DER on AMI reported by one dev). — [Apple dev forum 829621](https://developer.apple.com/forums/thread/829621), [Apple dev forum 819555](https://developer.apple.com/forums/thread/819555)
- WhisperKit (Argmax): open-source SpeakerKit does pyannote-based diarization, but "real-time transcription with speakers" requires the paid Argmax Pro SDK (gated, 14-day trial). — [WhisperKit README](https://raw.githubusercontent.com/argmaxinc/WhisperKit/HEAD/README.md), [Argmax docs](https://app.argmaxinc.com/docs)

### Inferences
- For a single shared microphone, the realistic candidates are AssemblyAI STT-3.7-Realtime, Deepgram Nova-3, Speechmatics, Soniox, ElevenLabs Scribe v3 Live, Voxtral Realtime (no turn detection with diarization), Azure, AWS.
- Deepgram's best end-of-turn model (Flux) and its diarization are mutually exclusive; you must choose Nova-3 + diarize (with classic endpointing) or Flux without speaker labels.

### Gaps
- whisper.cpp: I did not verify current streaming diarization status (historically only an experimental "tinydiarize" mode for speaker-turn tokens; treat as unverified).
- Gladia: live config reference was truncated; could not definitively confirm absence of live diarization.
- Newer entrants named on Artificial Analysis (Cartesia Ink-2, Microsoft MAI-Transcribe, Meta Muse, xAI Grok Voice Transcribe, NVIDIA Nemotron ASR Streaming) — diarization support in streaming not checked.

## 2. Per-vendor numbers: latency, end-of-turn, medical vocab, accents, price, free credits, SDKs, transport

### Takeaway
Cheapest with diarization: Soniox ($0.12/h incl.). Best documented free credits: Deepgram $200, Speechmatics $100, AssemblyAI $50. Lowest measured latency: Deepgram Flux/Nova-3 (20–60 ms after end of speech in AA benchmark) but lower accuracy; ElevenLabs Scribe v2 Realtime led accuracy at ~140 ms (v3 Live not yet independently benchmarked). Medical: Deepgram Nova-3 Medical (streaming, keyterms), Speechmatics Oak 1, AWS Transcribe Medical, ElevenLabs healthcare variant (ElevenAgents).

### Cited Findings
**Independent latency/accuracy (Artificial Analysis AA-WER Streaming, 1 Jun 2026 — possibly out of date; latency measured from end of speech via Silero VAD; ~8 h audio incl. AgentTalk, Earnings22, VoxPopuli)** — [Artificial Analysis article](https://artificialanalysis.ai/articles/new-streaming-speech-to-text-benchmark-aa-wer-streaming)
- ElevenLabs Scribe v2 Realtime: final WER 3.64% @ 0.14 s; first partial 3.65% @ 0.13 s; $6.50 per 1k min.
- Cartesia Ink-2: 3.59% final @ 0.21 s (semantic endpoints); 3.66% @ 0.09 s (external endpoints), $4/1k min.
- AssemblyAI U3 Realtime Pro: first partial 4.46% @ 0.47 s.
- Deepgram Nova-3 Realtime: ~6.7% @ 0.06 s. Deepgram Flux: 7.36% @ 0.02 s.
- Soniox Realtime: latency 0.05–0.06 s, cheapest ($2/1k min), cited as least accurate (11.9% WER, partial vs final not stated).
- OpenAI GPT Realtime Whisper: 5.1% final / 7.5% partial. Voxtral Mini Transcribe Realtime: 5.3% final / 9.6% partial.
- Price range for streaming STT: $2–17 per 1k min. "No universal leader" across datasets.
- Secondary reports claim later leaders (Meta Muse Voice Transcribe at 3.1% WER; Microsoft MAI-Transcribe-2-Streaming) — not verified on the live leaderboard. — [tech-insider](https://tech-insider.org/?p=23163), [AA streaming leaderboard](https://artificialanalysis.ai/speech-to-text/streaming)

**Deepgram**
- Streaming prices (promo, PAYG): Flux EN $0.0065/min ($0.39/h); Nova-3 mono $0.0048/min ($0.29/h); diarization add-on +$0.0020/min (+$0.12/h); keyterm add-on +$0.0013/min (+$0.08/h). → Nova-3 + diarize + keyterms ≈ $0.49/h. — [Deepgram pricing](https://deepgram.com/pricing)
- Free: $200 credit, no expiry, no card; PAYG 150 concurrent streams. — [Deepgram pricing](https://deepgram.com/pricing)
- Flux: turn events EndOfTurn / EagerEndOfTurn / TurnResumed; `eot_threshold` default 0.7, `eager_eot_threshold` 0.3–0.9, `eot_timeout_ms` default 5000; ~260 ms end-of-turn detection; `/v2/listen` only; SDKs Python, JS, Java, C#. — [Deepgram Flux quickstart](https://developers.deepgram.com/docs/flux/quickstart)
- Nova-3 Medical: `model=nova-3-medical`, batch + streaming, keyterm prompting up to 100 terms, mid-stream Configure updates; vendor-claimed 6.79% keyword error rate on medical terms, 93.99% keyword recall. — [Deepgram keyterm docs](https://developers.deepgram.com/docs/keyterm), [Deepgram Nova-3 Medical blog](https://deepgram.com/learn/introducing-nova-3-medical-speech-to-text-api) (2025, possibly out of date). Nova-3 Medical streaming price not listed on pricing page.

**AssemblyAI**
- Prices (billed on session time): STT-3.7-Realtime $0.30/h; STT-3.7-Realtime-Agent $0.45/h; Universal-3.6 Pro $0.45/h; Universal-Streaming English (legacy) $0.15/h. Streaming diarization +$0.12/h on 3.7 models. Keyterms included (up to 100, updatable mid-stream). → 3.7-Realtime + diarization = $0.42/h. — [AssemblyAI pricing](https://www.assemblyai.com/pricing)
- Free: $50 credits, no card; free tier 5 new streams/min; PAYG 100 new streams/min. — [AssemblyAI pricing](https://www.assemblyai.com/pricing)
- Turn detection: Agent variant uses punctuation-based end-of-turn (terminal . ? ! after silence) tuned with `min_turn_silence` / `max_turn_silence`; LiveKit "balanced" mode = max_turn_silence 1280 ms. — [AssemblyAI product page](https://www.assemblyai.com/products/streaming-speech-to-text), [LiveKit AssemblyAI plugin](https://docs.livekit.io/agents/models/stt/plugins/assemblyai/)
- Earlier vendor claim for Universal-3 Pro Streaming: P50 ~150 ms / P90 ~240 ms after VAD endpoint (possibly out of date, older model). — [AssemblyAI blog](https://www.assemblyai.com/blog/universal-3-pro-streaming)
- SDKs: Python and JavaScript SDKs + raw WebSocket. — [AssemblyAI docs](https://www.assemblyai.com/docs/streaming/diarization-and-multichannel.md)

**Speechmatics**
- Real-time list prices: Standard $0.45/h, Enhanced $0.80/h, Melia 1 $0.40/h, Medical Oak 1 $0.46/h, Linden 1 (voice agents) $0.30/h promo. Diarization included. — [Speechmatics pricing](https://www.speechmatics.com/pricing)
- Free: $100 credits, no card, valid 12 months; free tier 2 concurrent real-time sessions (paid: 50). — [Speechmatics pricing](https://www.speechmatics.com/pricing)
- Latency controls: `max_delay` 0.7–4 s (docs default 4 s; LiveKit default 1.0), `enable_partials` (default false), `end_of_utterance_silence_trigger` (example 0.75 s), `ForceEndOfUtterance` for your own EOT model. Vendor claims ~500 ms partials, <1 s finals. — [Speechmatics turn detection docs](https://docs.speechmatics.com/speech-to-text/realtime/end-of-turn), [Speechmatics comparison](https://www.speechmatics.com/how-we-compare/assemblyai-alternative.md)

**Soniox**
- $0.12/h real-time (stt-rt-v6, calculator updated June 2026), diarization/language ID/formatting included; custom context billed as text tokens ($4/1M). — [Soniox pricing](https://soniox.com/pricing)
- Endpoint detection emits `<end>` token; `max_endpoint_delay_ms` 500–3000 (default 2000). Endpoint detection / manual finalization REDUCE diarization accuracy (Soniox recommends disabling for best diarization). — [Soniox endpoint docs](https://soniox.com/docs/stt/rt/endpoint-detection), [Soniox turn-detection page](https://soniox.com/speech-to-text/features/turn-detection)
- SDKs: Python SDK; Web SDK `@soniox/speech-to-text-web`; LiveKit and Pipecat plugins exist. — [Soniox diarization page](https://soniox.com/speech-to-text/features/diarization), [Soniox Web SDK README](https://unpkg.com/@soniox/speech-to-text-web@1.4.0/README.md), [LiveKit Soniox plugin](https://docs.livekit.io/agents/models/stt/plugins/soniox/)

**ElevenLabs**
- Scribe v3 Live: ~150 ms latency (vendor, excl. network); $0.22/h on all plans; diarize adds draft speaker labels to partials; turn detection + manual commit; "predictive transcription"; PCM 8–48 kHz, μ-law; Python + TypeScript SDKs, React hook `useScribe`. Claims 43% fewer errors than v2 Realtime. — [ElevenLabs realtime STT API page](https://elevenlabs.io/realtime-speech-to-text-api)
- Vendor-claimed diarization error rate 3.1% (English part of ElevenLabs' own dataset) vs 5.9–7.3% for other realtime models tested; healthcare version in ElevenAgents; keyterm library (third-party reports say up to 10,000 terms — unverified). — [ElevenLabs blog](https://elevenlabs.io/blog/scribe-v3), [alphasignal](https://alphasignal.ai/news/elevenlabs-scribe-v3-cuts-live-transcription-errors-by-43-across-102-languages)
- Diarization cannot be combined with `filter_background_audio`. — [ElevenLabs guide](https://elevenlabs.io/docs/eleven-api/guides/how-to/speech-to-text/realtime/diarization.md)

**OpenAI**
- `gpt-live-transcribe` $0.017/min ($1.02/h); `gpt-realtime-whisper` $0.017/min; `gpt-transcribe` $0.0045/min; `gpt-4o-transcribe-diarize` $0.006/min (batch). No free tier listed. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- `gpt-live-transcribe` does not support server_vad/semantic_vad; use client VAD + `input_audio_buffer.commit`; `transcription.delay` minimal…xhigh; transport WebSocket (server) or WebRTC (browser), 24 kHz PCM16. — [OpenAI guide](https://developers.openai.com/api/docs/guides/realtime-transcription.md)

**Mistral Voxtral**
- Realtime $0.006/min ($0.36/h), batch $0.003/min; realtime latency configurable to sub-200 ms; open weights (Apache 2.0, ~4B). — [Mistral Voxtral Transcribe 2](https://mistral.ai/news/voxtral-transcribe-2) (early 2026, possibly out of date)
- Up to 8 reference clips (3–15 s) for named speakers; max 10 speakers; no overlapping speech; diarization and turn detection mutually exclusive. — [Mistral docs](https://docs.mistral.ai/studio/audio/speech-to-text/diarize-speakers)

**Azure / AWS / Google / Gladia**
- Azure: F0 free tier 5 audio hours/month real-time; real-time diarization billed as a per-hour add-on feature (exact $ amounts were masked in fetched pages — verify in calculator). — [Azure Speech pricing](https://azure.microsoft.com/en-us/pricing/details/speech/)
- AWS Transcribe Medical streaming: US English only, 2–5 speakers best. — [AWS docs](https://docs.aws.amazon.com/transcribe/latest/dg/conversation-diarization-streaming-med.html)
- Gladia: vendor claims partials <103 ms; real-time from ~$0.25–0.75/h depending on plan; free credits quoted inconsistently (€50 vs other figures). — [Gladia pricing](https://www.gladia.io/pricing.md), [Gladia blog](https://www.gladia.io/blog/best-real-time-stt-models-for-meeting-assistants-2026)

**Apple on-device**
- SpeechTranscriber latency reports vary: one dev ~2.2 s end-of-speech→final, ~1.45 s avg after `prepareToAnalyze` (range 0.05–3 s); another 14+ s on an iOS 26 beta; volatile results match final ~95% for short utterances. Free, on-device, no diarization. — [Apple dev forum 794720](https://developer.apple.com/forums/thread/794720), [Apple dev forum 795924](https://developer.apple.com/forums/thread/795924)

### Inferences
- Effective per-hour price with diarization: Soniox $0.12; ElevenLabs v3 Live $0.22 (diarization add-on not mentioned on page — appears included, verify); Voxtral $0.36; AssemblyAI 3.7 $0.42; Speechmatics $0.40–0.80; Deepgram Nova-3 ≈ $0.41 (+ keyterms $0.49); OpenAI live $1.02 (no diarization).
- For a hackathon, all of the above are effectively free within signup credits (one 10-min session ≈ $0.02–0.08).
- For "hint" generation, partial text from the doctor is what matters; Deepgram, ElevenLabs, Soniox and AssemblyAI all emit partials well under 0.5 s per AA data.

### Gaps
- Accented / non-native English: found no independent streaming benchmark specific to non-native speakers. AA's AgentTalk and VoxPopuli (non-native European parliament speech) sets are the closest proxy; VoxPopuli leaders were AssemblyAI (final) and Google (partial). — [AA article](https://artificialanalysis.ai/articles/new-streaming-speech-to-text-benchmark-aa-wer-streaming)
- Scribe v3 Live, AssemblyAI STT-3.7-Realtime and Soniox v6 are newer than the AA benchmark; no independent latency/WER found for them.
- Soniox signup credits, ElevenLabs free-plan STT allowance, Azure and AWS per-hour prices: not verified in this pass (historically AWS standard streaming ~$0.024/min and Medical ~$0.075/min — unverified, possibly out of date).
- Medical keyterm support on Soniox (context), Speechmatics (custom dictionary) and AssemblyAI (keyterms) exists but medical-term accuracy for these was not independently benchmarked.

## 3. How good is streaming diarization with ONE far-field phone mic, and when do labels arrive?

### Takeaway
Mediocre and unstable at session start. Independent-ish numbers are poor (DER 31–39% for commercial streaming systems on hard DIHARD III audio; vendor numbers much better on clean 2-speaker calls). All vendors document misassignment for short turns (<1 s or <3 words), overlaps, early-session turns and mic bleed. Speaker labels usually arrive with or after the FINAL text, not reliably with partials — except ElevenLabs v3 Live (draft labels on partials, revisable) and Azure (opt-in intermediate labels).

### Cited Findings
- pyannoteAI benchmark (27 Nov 2026, DIHARD III, 11 domains incl. clinical; vendor-run by a competitor, no code released; tested older models): overall DER pyannote 19.8%, Speechmatics RT v2 31.3%, Deepgram Nova-3 39.1%, AssemblyAI Universal Streaming v3 39.2%; "clinical" domain: pyannote 19.8% vs others 25.6–42.1%; missed speech is the largest error component (19.7–25.3%). — [pyannoteAI blog](https://www.pyannote.ai/blog/streaming-diarization-benchmark)
- Voice Arena Diarization Bench ("early results", batch not streaming): cpWER AssemblyAI Universal-3.6 Pro 47.81%, Soniox v5 async 48.28%, Speechmatics Enhanced 66.07%, Deepgram Nova-3 71.89%. — [Voice Arena](https://voicearena.com/diarization-bench)
- AssemblyAI-authored streaming cpWER table: Speechmatics Enhanced Realtime 37.14%, Soniox Realtime 42.78%, Deepgram Nova-3 56.09% (vendor content). — [AssemblyAI guide copy](https://assemblyai-new.webflow.io/blog/top-speaker-diarization-libraries-and-apis)
- AssemblyAI vendor claims: Universal-3 Pro streaming 2x better cpWER than Nova-3 on 2-speaker telephony, 91% fewer phantom turns; 3.7 update cites calls and meetings "recorded on a single distant microphone"; no datasets named. — [AssemblyAI blog](https://www.assemblyai.com/blog/streaming-diarization-major-upgrade)
- ElevenLabs vendor claim: Scribe v3 Live 3.1% DER (own English data). — [ElevenLabs blog](https://elevenlabs.io/blog/scribe-v3)
- AssemblyAI documented limits: turns <~1 s → `speaker_label: "PENDING"`; first 1–2 turns may be misassigned; overlap assigned to one speaker; noise and mic bleed increase errors; advises letting each speaker say a few complete sentences before trusting labels. — [AssemblyAI docs](https://www.assemblyai.com/docs/streaming/diarization-and-multichannel.md)
- Label timing by vendor:
  - AssemblyAI: non-final words never carry speaker; turn-level label on Turn events; on 3.7, label final at end of turn, no revision. — [docs](https://www.assemblyai.com/docs/streaming/diarization-and-multichannel.md), [blog](https://www.assemblyai.com/blog/streaming-diarization-major-upgrade)
  - ElevenLabs v3 Live: partials carry draft `speaker_id` (or null); final labels arrive in a separate `diarized_transcript` event after each `committed_transcript` (match on `segment_index`); `speakers_merged` events can relabel history; diarization does not delay commits. — [ElevenLabs guide](https://elevenlabs.io/docs/eleven-api/guides/how-to/speech-to-text/realtime/diarization.md)
  - Soniox: labels stream with tokens but "can briefly switch and then settle"; whether non-final tokens carry speaker is not documented (example skips non-final tokens). — [Soniox diarization page](https://soniox.com/speech-to-text/features/diarization)
  - Azure: partial labels only with `DiarizeIntermediateResults=true`; early partials may be "Unknown". — [Microsoft Learn](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/get-started-stt-diarization)
  - AWS: labels only on completed segments, none on partials. — [AWS docs](https://docs.aws.amazon.com/transcribe/latest/dg/conversation-diarization-streaming-med.html)
  - Voxtral: `transcription.segment` events with speaker_id replace text deltas (so no separate unlabeled partial stream). — [Mistral docs](https://docs.mistral.ai/studio/audio/speech-to-text/diarize-speakers)
- NVIDIA voice-agent docs: streaming diarizers more likely to merge/swap similar-sounding speakers and under-represented accents. — [NVIDIA NeMo docs](https://docs.nvidia.com/nemo/labs-voice-agent/about/core-concepts/speech-pipeline/speaker-diarization)
- Soniox: endpoint detection lowers diarization accuracy (trade-off between fast end-of-turn and good labels). — [Soniox turn detection](https://soniox.com/speech-to-text/features/turn-detection)

### Inferences
- In this scenario the patient's phone is near the patient and far from the doctor, so voices differ strongly in level and timbre — this helps diarization somewhat, but non-native accents, similar voices (same gender/age students) and short answers ("yes", "no", "mm-hm") are exactly the documented failure modes.
- Expect the first ~1–2 turns to be unreliable; a short scripted warm-up ("Hello, I'm Dr X" / "Hi, I'm Y") at session start would let the diarizer build profiles before hints matter.
- Because labels mostly arrive with final text, a hint pipeline that needs "doctor just asked X" will wait for the final/turn end anyway; this adds ~0.2–1.3 s depending on turn-silence settings.

### Gaps
- No independent, published benchmark of streaming diarization specifically for 2 speakers, 1 phone mic, same room, with label-latency measurement. Reddit/HN searches returned no usable developer threads in this pass.
- Scribe v3 Live and AssemblyAI 3.7 diarization claims are vendor-only and 1–3 weeks old.

## 4. Alternatives: two phones / multichannel, crosstalk, enrolment, LLM role mapping

### Takeaway
Two close-talk streams (one per speaker, role known by device) remove the diarization problem but introduce crosstalk: each mic hears both people, producing duplicate text. Fixes: run one STT session per stream, then de-duplicate by comparing time-aligned energy (the near mic is much louder for its wearer) and/or text overlap. Voice enrolment is available in streaming at Speechmatics (5–30 s sample) and Voxtral (3–15 s reference clips). An LLM can map "speaker 0/1" to doctor/patient reliably from content.

### Cited Findings
- AssemblyAI multichannel streaming pattern: one session per channel ("create a separate session for each channel"), examples with `min_turn_silence` 160 ms / `max_turn_silence` 400 ms. — [AssemblyAI docs](https://www.assemblyai.com/docs/streaming/diarization-and-multichannel.md)
- Gladia live returns a `channel` index per utterance for multichannel audio. — [Gladia live WebSocket](https://docs.gladia.io/api-reference/v2/live/websocket.md)
- Research (CTRnet, IJCAI 2024): close-talk mic has much higher energy for its own wearer; this energy cue plus linear filtering is used to identify and cancel crosstalk picked up by other speakers' close-talk mics. — [arXiv 2405.20402](https://www.arxiv.org/pdf/2405.20402)
- Descript multitrack: detects regions where the same words appear on more than one track and removes them from the combined transcript; warns loud bleed can still misattribute words. — [Descript on Medium](https://medium.com/descript/how-descript-handles-mic-bleed-in-multitrack-recordings-233013e02ed4)
- Crosstalk in multi-mic rooms can cause recognition errors and hallucinated text in ASR. — [Preprints 2025](https://www.preprints.org/manuscript/202509.2532)
- Speechmatics real-time speaker identification: enable `get_speakers` to get speaker identifiers; pass saved identifiers with labels (e.g. "Doctor", "Patient") in `speaker_diarization_config.speakers`; recommended 5–30 s enrolment audio per speaker; up to 50 identifiers; `speaker_sensitivity` tunes preference for enrolled speakers; NOT supported on Melia 1 and Oak 1 (so not with the medical model). — [Speechmatics RT speaker ID](https://docs.speechmatics.com/speech-to-text/realtime/realtime-speaker-identification), [Speechmatics speaker ID feature](https://docs.speechmatics.com/speech-to-text/features/speaker-identification)
- Mistral Voxtral: up to 8 reference clips (3–15 s) to keep named speakers; labels otherwise only consistent within a session. — [Mistral docs](https://docs.mistral.ai/studio/audio/speech-to-text/diarize-speakers)
- ElevenLabs v3 Live: `infer_speaker_names=true` emits a `speaker_names` map inferred from content. — [ElevenLabs guide](https://elevenlabs.io/docs/eleven-api/guides/how-to/speech-to-text/realtime/diarization.md)
- LLM role mapping: arXiv 2509.15082 prompts an LLM with transcript + labels to output a label→identity map; 29.7% relative error reduction on a patient–clinician dataset; DiarizationLM shows role filling (doctor/patient) usually works without extra metadata. — [arXiv 2509.15082](https://arxiv.org/html/2509.15082v1), [DiarizationLM](https://arxiv.org/pdf/2401.03506)
- LLM correction models generalize poorly across ASR engines when fine-tuned (prompted use avoids this). — [arXiv 2406.04927](https://arxiv.org/html/2406.04927v3)
- Clinical role identification (doctor vs patient vs assistant) from diarized text with BERT studied in medRxiv 2025. — [medRxiv](https://www.medrxiv.org/content/10.1101/2025.08.14.25332837.full.pdf)

### Inferences
- Practical crosstalk fix for 2 phones (not found as a packaged API feature; engineering recipe): timestamp both streams on a shared clock (send both to one backend), compute short-window RMS per stream, and for each STT word/turn keep it only on the stream where the speaker's energy is clearly higher (e.g. ≥6 dB); additionally drop a turn if its text fuzzy-matches a turn on the other stream within ±1 s. Simpler: client-side VAD gating that only forwards audio when local energy exceeds the other device's by a margin (dominant-speaker selection, as used in conferencing).
- Phone echo cancellation (WebRTC AEC / iOS voice-processing mode) does NOT remove the other person's live voice, only far-end playback; crosstalk needs the energy/text approach.
- Hybrid: patient's phone only + diarization, with role mapping trivially by loudness (patient is near-field) or by LLM from content (doctor asks questions, patient reports symptoms). The LLM already in the loop can assign roles for free in its prompt.
- Enrolment via a 5 s voice sample is shorter than Speechmatics' recommended 5–30 s; a scripted 10–15 s intro per student is safer.
- Doctor without a phone: fall back to single-phone diarization; with a phone, use 2-stream mode. Design the backend to handle both.

### Gaps
- No vendor offers built-in cross-stream crosstalk suppression for two independent phones; no published evaluation of energy-gating vs text-dedup for this exact setup found.
- Whether an iOS app can capture the patient's Bluetooth earbud mic and the phone mic simultaneously (a cheap 2-channel setup on one device) was not verified; Bluetooth HFP mic is narrowband and switches playback to low quality (general knowledge, not verified here).

## 5. Recommendation: (a) 24-hour hackathon, (b) best quality

### Takeaway
(a) Hackathon: AssemblyAI STT-3.7-Realtime with `speaker_labels=true` on the patient's phone (one stream), keyterms for medical words, LLM maps A/B → doctor/patient; Deepgram Nova-3 + diarize as the equal alternative if the $200 credit and Pipecat/LiveKit maturity matter more. Add optional "second phone" mode for the doctor. (b) Quality: two close-talk streams with energy-based crosstalk de-duplication, each on a strong low-latency model (ElevenLabs Scribe v3 Live or AssemblyAI 3.7), and single-stream diarization + enrolment (Speechmatics) or LLM mapping as fallback.

### Cited Findings
- AssemblyAI: $50 free credits, no card; diarization +$0.12/h; keyterms included (100, mid-stream updates); per-word speaker labels; label final at turn end; Python/JS SDKs; LiveKit plugin. — [AssemblyAI pricing](https://www.assemblyai.com/pricing), [AssemblyAI blog](https://www.assemblyai.com/blog/streaming-diarization-major-upgrade), [LiveKit plugin](https://docs.livekit.io/agents/models/stt/plugins/assemblyai/)
- Deepgram: $200 free credit; Nova-3 + diarize + keyterm ≈ $0.49/h; mature SDKs (Python, JS, Java, C#); Pipecat/LiveKit plugins; but Flux (best EOT) has no diarization. — [Deepgram pricing](https://deepgram.com/pricing), [Deepgram changelog](https://developers.deepgram.com/changelog/2026/8/19), [Pipecat Deepgram](https://docs.pipecat.ai/server/services/stt/deepgram)
- ElevenLabs Scribe v3 Live: best vendor-claimed diarization (3.1% DER), draft labels on partials, $0.22/h, React hook; launched 10 Nov 2026 (very new). — [ElevenLabs API page](https://elevenlabs.io/realtime-speech-to-text-api), [ElevenLabs blog](https://elevenlabs.io/blog/scribe-v3)
- Speechmatics: $100 credits, enrolment-based speaker ID in realtime (not on medical Oak 1), but free tier capped at 2 concurrent sessions. — [Speechmatics pricing](https://www.speechmatics.com/pricing), [Speechmatics speaker ID](https://docs.speechmatics.com/speech-to-text/realtime/realtime-speaker-identification)

### Inferences
- Hackathon ranking (integration speed + free credits + streaming diarization that works today):
  1. AssemblyAI STT-3.7-Realtime + speaker_labels — good docs, labels final at turn end (no relabel logic), keyterms free, $50 credit ≈ 120 h.
  2. Deepgram Nova-3 + diarize — $200 credit, most tutorials/plugins; labels per word; weaker diarization in third-party tests.
  3. ElevenLabs Scribe v3 Live — likely best accuracy and partial-with-label UX, but 18 days old, merge/relabel events add client complexity.
  4. Soniox — cheapest ($0.12/h incl. diarization), very low latency, Web SDK; trade-off endpointing vs diarization; free credits unverified.
  5. Speechmatics — strong diarization + enrolment; 2-session free cap; higher price.
  6. Voxtral Realtime — cheap/open weights, but no turn detection when diarizing.
  Not suitable for streaming diarization: OpenAI live models, Google Chirp 3, Apple SpeechAnalyzer, Gladia (unconfirmed), WhisperKit OSS.
- Quality ranking (accuracy of who-said-what, latency, medical words):
  1. Two close-talk streams (patient phone/earbud + doctor phone), one STT session each, energy+text crosstalk dedup; model ElevenLabs Scribe v3 Live or AssemblyAI 3.7 (or Deepgram Flux for fastest EOT since no diarization needed per stream). Roles known by device → no diarization error.
  2. Single stream + Speechmatics Enhanced with enrolled "Doctor"/"Patient" voices (10–30 s intro).
  3. Single stream + ElevenLabs v3 Live / AssemblyAI 3.7 diarization + LLM role mapping + loudness heuristic.
- Two-stream mode also allows using Deepgram Flux (≈260 ms EOT, EagerEndOfTurn) on the doctor stream — the best end-of-turn signal for timing hints — which is impossible with single-stream diarization on Deepgram.
- Budget is a non-issue at hackathon scale: 20 h of testing costs ≈ $2.40 (Soniox) to ≈ $10 (Deepgram/AssemblyAI) per stream.

### Gaps
- No hands-on test was possible; rankings combine vendor docs, one competitor-run benchmark and a June 2026 latency benchmark that predates the newest models. A 30-minute bake-off with recorded role-play audio (same phone, same room, non-native speakers) is the only way to settle which diarizer works best.
- Hands-on result (28 Nov 2026): in our own test, Deepgram Nova-3 heard only one voice on the doctor phone, and it was about 3 times slower than Flux at ending a turn. We stay on Flux. See `nova3_speaker_labels_test.md`.
