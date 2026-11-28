# Realtime voice platforms, orchestration frameworks and transport for a "whisper coach" (state: 28 Nov 2026)

Scope note: the app is a passive listener (two humans in one room), a selective speaker (rare hints) and has one-sided output (only the patient actor's earbud and phone screen). Research done 28 Nov 2026 with about 30 search/fetch calls. Official pages were fetched for OpenAI pricing, OpenAI VAD docs, Gemini 3.8 Live guide, Gemini pricing, LiveKit pricing and LiveKit subscription docs. Most other numbers come from third-party blogs (marked). Items marked "[unverified]" come from the researcher's background knowledge and were not confirmed by a source in this session.

## 1. Speech-to-speech (S2S) APIs: models, prices, latency, fit for "listen silently, speak rarely"

### Takeaway
S2S APIs can technically be held silent (OpenAI: VAD with `create_response` off, or no turn detection plus manual `response.create`; Gemini 3.8 Live: proactive audio is on by default and answers only "when addressed"), but none returns speaker-labelled transcripts, all mix both humans into one input stream, and they keep billing and accumulating context for all listened audio. They are a poor fit for the core loop; a cascaded STT -> LLM -> TTS pipeline gives the control this pattern needs. Gemini Live is the cheapest S2S option (about $0.005/min in, $0.018/min out).

### Cited Findings
**OpenAI (official pricing page, fetched 28 Nov 2026)**
- Current realtime models listed: `gpt-realtime-2.1`, `gpt-realtime-2.1-mini`, `gpt-realtime-2`, `gpt-realtime-1.5`, `gpt-realtime-mini`, `gpt-realtime`. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- `gpt-realtime-2.1`: audio $32 in / $64 out / $0.40 cached per 1M tokens; text $4 / $24. `gpt-realtime-2.1-mini`: audio $10 / $20 / $0.30 cached; text $0.60 / $2.40. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- New "Live" models billed per minute: `gpt-live-1.1` and `gpt-live-1` at $0.05/min active, $0.02/min standby (billed per second). — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- Transcription: `gpt-realtime-whisper` and `gpt-live-transcribe` $0.017/min (live); `gpt-transcribe` $0.0045/min (batch); `gpt-4o-transcribe-diarize` $0.006/min (batch, with diarization); `gpt-4o-mini-transcribe` $0.003/min. TTS: `gpt-4o-mini-tts` $12 per 1M audio output tokens. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- Data residency (regional processing) endpoints: +10% uplift for models released on or after 5 Mar 2026. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- Token accounting (third-party): user audio 1 token/100 ms (600 tokens/min), assistant audio 1 token/50 ms (1,200 tokens/min). Per-minute estimates: user speech $0.019/min (2.1) or $0.006 (mini); assistant speech $0.077/min or $0.024; typical session $0.06-0.11/min (2.1) or $0.02-0.05 (mini); worst case uncached up to about $0.46/min because each response re-sends prior audio. — [Fora Soft, Nov 2026](https://www.forasoft.com/blog/article/openai-realtime-api-pricing)
- Deprecations (third-party, citing OpenAI notices): `gpt-realtime` and `gpt-realtime-mini` shut down 20 Jan 2027 (replace with 2.1 / 2.1-mini); `gpt-4o-mini-tts`, `tts-1` 6 Jan 2027; `whisper-1`, `gpt-4o-transcribe`, `gpt-4o-transcribe-diarize` 26 Feb 2027. — [Fora Soft](https://www.forasoft.com/blog/article/openai-realtime-api-pricing). Note: these batch transcription models are still on the official price list, so avoid building on the ones with a 2027 shutdown; use `gpt-transcribe` instead.
- Latency (third-party): Realtime API "a few hundred ms" (about 300 ms); a cascade adds 300-800 ms, roughly 600-1,100 ms total. — [Fora Soft](https://www.forasoft.com/blog/article/openai-realtime-api-pricing)
- Turn detection controls (official): `session.audio.input.turn_detection` can be `server_vad` (params `threshold`, `prefix_padding_ms`, `silence_duration_ms`), `semantic_vad` (`eagerness` low/medium/high/auto), or omitted/`null`. Flags `create_response` and `interrupt_response` apply in speech-to-speech sessions; for the live transcription models `gpt-live-transcribe` / `gpt-realtime-whisper` turn detection must be null and the client sends `input_audio_buffer.commit`. — [OpenAI VAD guide](https://developers.openai.com/api/docs/guides/realtime-vad)
- The VAD page does not document out-of-band responses or diarization in realtime input transcription. — [OpenAI VAD guide](https://developers.openai.com/api/docs/guides/realtime-vad)

**Google Gemini Live (official docs, fetched)**
- `gemini-3.8-live` is GA; baseline `gemini-live-2.5-flash-native-audio` also GA (Vertex naming). — [Gemini 3.8 Live developer guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-live)
- Proactive audio is "Enabled by default in 3.8 Live": model filters ambient noise and background speech and responds only when the user addresses it; no config options; legacy `proactivity` field must be removed. Affective dialogue also on by default. — [Gemini 3.8 Live guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-live)
- Input transcription via `input_audio_transcription` (`AudioTranscriptionConfig` with `custom_vocabulary` for medical terms); output transcription via `output_audio_transcription`. Speaker diarization not mentioned. Claims "sub-second latency", no benchmark. Input 16 kHz 16-bit PCM in 20-100 ms chunks, output 24 kHz PCM. — [Gemini 3.8 Live guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-3-8-live)
- On older models proactive audio is set via `proactivity: {proactive_audio: true}` in setup; Google says it helps ignore background noise and side conversations. — [Vertex Live capabilities](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/live-api/configure-gemini-capabilities)
- Pricing (official Gemini API page): `gemini-3.8-live`, `gemini-3.8-live-extended-thinking`, `gemini-3.1-flash-live-preview`: audio $3.00/1M in (about $0.005/min), $12.00/1M out (about $0.018/min); `gemini-2.5-flash-native-audio-preview-12-2025` $3 / $12. Free tier exists for all of them, but free-tier content is used to improve Google products. Also `gemini-3.5-transcribe-live` ($0.005/min in) and `gemini-3.5-live-translate-preview`. — [Gemini API pricing](https://aistudio.google.com/docs/pricing)
- Third-party claim: 3.1 Flash Live Preview and 2.5 Flash Native Audio preview shut down 17 Nov 2026 (conflicts with the official pricing page still listing them; unverified). — [Cekura](https://www.cekura.ai/blogs/gemini-live-api-pricing)

**Others (third-party sources, indicative only)**
- xAI Grok Voice Agent API: about $0.08/min (was $0.05 at launch). — [Activepieces](https://www.activepieces.com/blog/grok-voice-agent-api-pricing-speed-and-setup-2026)
- Ultravox: about $0.05/min after 30 free minutes; reportedly acquired by Inworld in Sept 2026. — [Micdrop](https://micdrop.dev/blog/top-speech-to-speech-apis-voice-agents); [Stream](https://getstream.io/blog/speech-apis/)
- Amazon Nova 2 Sonic: $3 / $12 per 1M speech tokens in/out, about $0.011/min modelled; Nova 2.5 Sonic reportedly GA Oct 2026 at the same price (unverified with AWS). — [Stream](https://getstream.io/blog/speech-apis/)
- Hume EVI: reportedly shutting down 13 Nov 2026 (third-party claim, not verified with Hume). — [Stork](https://www.stork.ai/blog/hume-ai-alternatives-2026)
- Kyutai Moshi / Unmute: no current 2026 data found in this session.

### Inferences
- With OpenAI Realtime you could set `turn_detection: server_vad` with `create_response: false`, and on each doctor turn the app decides whether to call `response.create` (with instructions "answer as patient in under 12 words"). But the model hears one mixed stream with two voices and does not know who is the doctor; output audio comes back on the one connection, so routing it only to the patient is your job anyway.
- Gemini 3.8 Live's proactive audio is designed for "respond when addressed". In this app the doctor never addresses the AI, so the behaviour is unpredictable: it may stay silent when a hint is needed, or answer the doctor in the patient's role. It cannot be configured on 3.8. Not recommended as the decision engine.
- S2S listening cost: about 600 audio tokens/min input over a 10-minute station is cheap on Gemini; on OpenAI 2.1 the re-sent context makes each hint response more expensive as the session grows (use mini or truncate).
- Best S2S use here: none in the core loop. A cascade with a fast text LLM and streaming TTS gives role-aware transcripts, a "no output" option and cheap rare speaking.

### Gaps
- Exact OpenAI Realtime model release dates and whether `gpt-realtime-2.1` input transcription supports diarization: not found.
- Gemini Live data residency regions and session time limits: not specified on the fetched page.
- Kyutai Moshi/Unmute status in 2026, Nova Sonic EU region availability: not verified.
- Measured latency numbers per S2S model from an independent benchmark: not found.

## 2. Voice agent platforms and orchestration frameworks: support for "diarized STT -> LLM that may return nothing -> TTS to one participant"

### Takeaway
Hosted "agent" platforms (ElevenLabs Agents, Vapi, Retell, Deepgram Voice Agent) assume a 1:1 caller-agent conversation that responds every turn; they fit poorly. Open frameworks (LiveKit Agents, Pipecat) allow full custom pipelines, multi-participant rooms and selective track subscription, so they fit, but need custom code because their defaults also link the agent to one participant. For a 24 h hackathon a plain WebSocket server is likely faster to build; LiveKit is the best upgrade path.

### Cited Findings
**LiveKit (official pricing page, fetched)**
- Build plan $0/month: 1,000 agent session minutes, 5 concurrent agent sessions, 5,000 WebRTC minutes, 100 concurrent connections, $2.50 LiveKit Inference credits (about 50 min), 1 agent deployment; no overage listed (stops at limit). Ship from $50/month: 5,000 agent min then $0.01/min, 20 concurrent. Scale from $500/month. Region pinning only on Scale and Enterprise. DPA standard on all plans; zero data retention listed as a feature (plan not clear). — [LiveKit pricing](https://livekit.com/pricing)
- Selective subscription: connect with `autoSubscribe: false` and call `publication.setSubscribed(true)`; server side `updateSubscriptions(room, identity, [trackSids], subscribe)`. The page does not cover permission-based blocking. — [LiveKit docs: subscribing](https://docs.livekit.io/home/client/tracks/subscribe/)
- [unverified] LiveKit also has `setTrackSubscriptionPermissions` on the local participant to allow only named identities to subscribe to a track, which would enforce "only the patient can hear the agent".
- RoomIO accepts a `participant` (identity) argument so the agent processes audio from one participant only; by default the agent links to a single participant. — [LiveKit field guide](https://livekit.com/field-guides/guide/setting-fixed-participant-agent-audio-processing); [RoomIO reference](https://docs.livekit.io/reference/python/livekit/agents/voice/room_io/index.html)
- Community: agent-published audio is received by all other participants by default; default dispatch assumes one participant talking to one agent. — [LiveKit community](https://community.livekit.io/t/do-agent-messages-go-to-all-participants-in-a-multi-participant-room/139); [community thread](https://community.livekit.io/t/the-agent-is-dispatched-only-for-the-first-participant/864)
- Cost estimate for a LiveKit Cloud voice agent all-in: about $0.04-0.13 per agent-minute including models (third-party). — [Fora Soft LiveKit guide](https://www.forasoft.com/blog/article/livekit-ai-agents-guide)
- [unverified] LiveKit offers text streams (`sendText`/`register_text_stream_handler`), RPC (`performRpc`) and data packets with `destination_identities`, which can push the screen note only to the patient; client SDKs exist for JS/React, React Native, Swift, Android/Kotlin, Flutter and Unity.

**Pipecat / Daily**
- Pipecat Cloud: Daily WebRTC at $0.004 per participant-minute; WebSocket transport billed to provider; default concurrency 10 instances. — [Pipecat Cloud pricing](https://www.daily.co/pricing/pipecat-cloud). Older note: agent compute "$0.01 per running agent" minute at GA (possibly outdated). — [Daily blog](https://www.daily.co/blog/pipecat-cloud-is-now-generally-available/)
- Daily transport supports multiple participants with individual audio tracks, a `participants()` method keyed by participant ID, `SendAppMessageFrame` via `send_app_message()`, and Daily server-side transcription forwarded to the bot (`on_transcription_message`). Recipient-specific audio routing was not found in docs. — [Pipecat Daily transport](https://docs.pipecat.ai/api-reference/server/services/transport/daily)
- Speechmatics added speaker diarization to Pipecat. — [Speechmatics](https://www.speechmatics.com/company/articles-and-news/pipecat-and-speechmatics-building-voice-agents-that-know-exactly-who-said-what)
- Pipecat's open Smart Turn v3 does turn detection at the framework level. — [Deepgram guide](https://deepgram.com/learn/real-time-voice-ai-stack-agents-architecture-guide)
- [unverified] daily-python `send_app_message(message, participant_id)` accepts a recipient; Pipecat has a `FastAPIWebsocketTransport` and `SmallWebRTCTransport` (free, peer-to-peer) for self-hosting.

**Deepgram**
- Voice Agent API billed on WebSocket time: Standard about $0.075/min PAYG ($0.068 Growth), Advanced $0.163/min; bring-your-own LLM/TTS $0.050-0.122/min (third-party consensus). — [Cartesia on Deepgram pricing](https://www.cartesia.ai/learn/deepgram-pricing); [imisofts](https://imisofts.com/blog/deepgram-pricing/)
- Flux English streaming about $0.0065/min promo ($0.0077 regular); streaming diarization add-on about $0.002/min (third-party, not confirmed on Deepgram page). — [Cartesia](https://www.cartesia.ai/learn/deepgram-pricing)

**AssemblyAI**
- Streaming diarization: Turn events include `speaker_label`, words include `speaker`; EU endpoint `streaming.eu.assemblyai.com` processes audio in the EU. — [AssemblyAI streaming docs](https://www.assemblyai.com/docs/api-reference/streaming-api/universal-streaming); [real-time docs](https://www.assemblyai.com/docs/api-reference/real-time)
- Universal-Streaming base $0.15/h, streaming diarization +$0.12/h (one pricing table conflicts and says not supported); AssemblyAI-STT-3.7-Realtime $0.30/h with speaker labels final at turn end. — [AssemblyAI blog](https://assemblyai.com/blog/streaming-diarization-major-upgrade); [changelog](https://assemblyai.com/changelog); [pricing](https://www.assemblyai.com/pricing.md)

**ElevenLabs**
- Agents about $0.08/min plus LLM; burst above concurrency reportedly $0.16/min; zero retention and EU residency mostly Enterprise-gated (third-party). — [Stork](https://www.stork.ai/blog/elevenlabs-agents-pricing-2026); [getmacha](https://www.getmacha.com/blog/elevenlabs-agents-complete-guide)
- Scribe v2 Realtime has no streaming diarization; batch Scribe v2 diarizes up to 32 speakers. Realtime price conflicts ($0.39/h vs $0.22/h). — [Stork Scribe](https://www.stork.ai/blog/elevenlabs-speech-to-text-scribe-2026); [opentranscription](https://opentranscription.io/blog/elevenlabs-scribe-v2.html)
- ElevenLabs Agents supports WebRTC transport. — [ElevenLabs blog](https://elevenlabs.io/blog/conversational-ai-webrtc)

**Vapi / Retell**: aggregated price comparisons exist ([voiceagentprices.com](https://voiceagentprices.com/)), but no evidence found that they support passive multi-speaker listening or one-sided output; both are phone/web 1:1 agent products.

### Inferences
- Key design trick that removes the need for live diarization: each actor uses their own phone as a separate audio source (separate WebSocket or separate LiveKit track). The stream identity gives the role for free. Cross-talk bleed (both phones hear both people in one room) must be handled: run STT per stream and drop a segment if the other stream has a louder/overlapping segment with the same words, or simply only act on doctor-stream finals. A single shared mic plus streaming diarization is the fallback.
- "LLM may return nothing": implement as a structured-output call (`{"hint": null}` or `{"hint": "..."}`) on each doctor final transcript; only then call TTS. This works in any framework or DIY.
- LiveKit: agent joins room, subscribes to both tracks (two STT streams, or one session per participant), publishes one hint audio track and restricts it to the patient (subscription permissions or patient-only subscription), sends the note via text stream/RPC to the patient identity. Realistic time to a working prototype for someone who knows LiveKit: a few hours; for newcomers, the multi-participant customisation is the risk.
- Hosted agent platforms (ElevenLabs, Vapi, Retell, Deepgram Voice Agent) are not recommended: they answer every turn, assume one human, and route audio back to the caller.

### Gaps
- Official confirmation of LiveKit text stream / RPC / per-identity track permission APIs (searches did not return those pages).
- Whether Pipecat Daily transport can publish audio to one participant only (not found).
- Vapi and Retell support for silent multi-party modes: not researched in depth.

## 3. DIY WebSocket server vs WebRTC

### Takeaway
For two phones in the same room on good Wi-Fi, a plain WebSocket server (browser mic -> PCM chunks -> server -> streaming STT -> LLM -> streaming TTS -> audio + JSON note back) is good enough and the fastest to build. WebRTC's main advantages (built-in echo cancellation, jitter handling, UDP) matter less here because hints play in an earbud and the audio path is short. The real risks are mobile Safari audio unlock, screen lock, and Bluetooth earbud profile switching.

### Cited Findings
- WebRTC clients include AEC, AGC and noise suppression in the media pipeline; with WebSocket you add echo cancellation yourself. — [LiveKit blog](https://livekit.com/blog/why-webrtc-beats-websockets-for-voice-ai-agents); [bloggeek](https://bloggeek.me/voice-ai/)
- Common guidance: WebSockets for server-to-server, WebRTC for mobile and web clients. — [bloggeek](https://bloggeek.me/voice-ai/)
- A developer measured median response latency essentially identical over WebSocket and WebRTC (LLM dominated), on a telephony path. — [dev.to (AWS builders)](https://dev.to/aws-builders/switching-my-ai-voice-agent-from-websocket-to-webrtc-what-broke-and-what-i-learned-3dkn); another developer switched back to WebSocket. — [dev.to](https://dev.to/nick_lackman/i-tested-our-websocket-audio-pipeline-with-webrtc-heres-why-i-switched-it-back-3g1j)
- OpenAI's own engineering post on low-latency voice at scale (WebRTC). — [OpenAI](https://openai.com/index/delivering-low-latency-voice-ai-at-scale)
- WebRTC on iOS Safari has worked since iOS 11; WebSocket builds must capture and downsample mic audio themselves (e.g. via AudioWorklet / ScriptProcessorNode). — [Stream](https://getstream.io/blog/webrtc-ai-voice-video/)
- [unverified] `getUserMedia` with `{echoCancellation: true, noiseSuppression: true}` gives browser AEC even without WebRTC peer connections in Chrome and Safari; iOS Safari requires a user gesture to start AudioContext playback; mic capture stops when the tab is backgrounded or the screen locks; HTTPS is required for mic access. Bluetooth earbuds switch iOS to the HFP/headset profile when their mic is used, which lowers audio quality; use the phone's built-in mic (or wired earbuds) on the patient phone.

### Inferences
- WebSocket is good enough when: same-room LAN/Wi-Fi, two clients, short hint clips, no barge-in needed, and a demo duration under about 15 minutes. Expect TCP head-of-line stalls only on bad networks.
- Mitigations: keep screen awake (Screen Wake Lock API in the browser [unverified on iOS version support]), show "tap to start" to unlock audio, send 16 kHz PCM16 in 20-100 ms frames, send the note JSON before the audio so the screen shows the hint first (fastest feedback).
- Prefer WebRTC (LiveKit) when going native apps, poor networks, more participants, or production.

### Gaps
- No authoritative source found on current iOS Safari behaviour for background mic/screen lock in 2026; needs device testing.

## 4. Existing similar products and research; lessons on latency and hint length

### Takeaway
AI simulated patients (where the AI plays the patient) are common in 2025-2026 research and apps; a "coach for a human patient actor" was not found as a product, so the concept looks novel. Call-center "whisper" agent assist is the closest analogue: vendors target 150-300 ms trigger-to-audio and keep prompts short; no controlled study on hint length was found.

### Cited Findings
- Apps: RehearseMD (iPhone, voice-first OSCE trainer, transcript and examiner-style scoring); OSCELab (iPad, AI virtual patients, $14.95 all-access). — [RehearseMD](https://apps.apple.com/us/app/-/id6759407928); [OSCELab](https://apps.apple.com/us/app/oscelab/id6757703626)
- MedSimAI (Cornell + partners): 410 students, 1,024 encounters across three schools, 59.5% repeated practice. — [arXiv 2503.05793](https://arxiv.org/html/2503.05793v2); [Cornell news](https://news.cornell.edu/index%2Ephp/stories/2025/03/medical-students-use-ai-practice-communication-skills)
- 2026 co-design study with 12 clinical-year students: AI patients "talk like a patient but feel different". — [arXiv 2602.05856](https://arxiv.org/html/2602.05856v1)
- 2026 pilot of an AI patient using Amazon Nova Sonic with 20 third-year students. — [search result, IWSDS 2026](https://aclanthology.org/2026.iwsds-1.16.pdf) (attribution to Nova Sonic from search summary; not opened)
- LLM virtual patient framework (2025): core LLM responses averaged about 2 s. — [arXiv 2508.13943](https://arxiv.org/abs/2508.13943)
- Whisper + GPT-4o + TTS virtual patient: students complained of significant time lag (older, about 2025). — [Research Square](https://www.researchsquare.com/article/rs-6272736/v1)
- Google AMIE video consultations (2026 preprint): asynchronous multi-agent architecture to balance low-latency dialogue with deep reasoning. — [arXiv 2608.09861](https://arxiv.org/html/2608.09861)
- April 2026 preprint compares a Gemini-based conversational medical AI against GPT-Realtime, with 10 residents as patient actors. — [arXiv 2605.09272](https://arxiv.org/pdf/2605.09272)
- CandorMD: audio simulation for error disclosure; a "thinking" indicator helped some users with latency. — [arXiv 2605.20701](https://arxiv.org/pdf/2605.20701)
- Agent assist: one vendor advertises earpiece whisper about 0.3 s after trigger; another says leading pipelines have about 150 ms median streaming latency and slower prompts arrive after the agent has already improvised. — [Acepeak](https://www.acepeak.com/products/ccaas/agent-assist/); [VoiceraCX](https://www.voiceracx.ai/blog/real-time-agent-assist)
- Cognitive load: listening to two voices at once is hard; on-screen suggestions impose a different load than audio. — [Voiso](https://voiso.com/articles/call-center-whisper/). A coaching guide caps whisper sessions at 15 minutes (no data). — [VICIstack](https://vicistack.com/blog/vicidial-whisper-coaching/)
- Assisted live-chat operators reported lower cognitive load. — [arXiv 2105.03986](https://arxiv.org/pdf/2105.03986)

### Inferences
- Hints should be a single short first-person sentence (target under about 12 words, about 3 s of speech) the actor can repeat verbatim; show the same text on screen so the actor can glance if they missed audio. The 12-word figure is a design heuristic, not a published threshold.
- Timing matters more than polish: a hint that starts after the actor has begun improvising is worse than none; also allow a "skip" when the actor is already answering (detect patient speech onset and cancel TTS).
- Interview/sales copilots (e.g. Cluely, Final Round AI) were not researched in this session.

### Gaps
- No study found that varies whisper hint length vs cognitive load.
- No published stack details for the medical apps listed.

## 5. Latency budget, post-session transcript, feedback

### Takeaway
A cascaded hint can start in about 0.7-1.2 s after the doctor stops speaking (endpointing about 300 ms + LLM TTFT 300-600 ms + TTS first byte 100-250 ms + network). To reliably beat 1 s, start the LLM on interim transcripts, use a fast small model, cap output length, and pre-generate likely hints. For the final transcript, record each phone's audio and re-run batch diarized STT after the session.

### Cited Findings
- Budget: good voice-to-voice 500-800 ms, acceptable 800 ms-1.2 s, beyond 1.5 s feels like hold. AWS guide targets: ASR final 100-200 ms, LLM TTFT 300-600 ms, TTS TTFB 100-250 ms, network 50-150 ms. — [Netguru](https://www.netguru.com/blog/voice-ai-low-latency-techniques); [AWS Builder Center](https://builder.aws.com/content/3JDFAfXBiuwPP5MPzgf4RUWSAIp/the-800ms-rule-budgeting-latency-for-a-real-time-voice-agent-on-aws)
- Twilio worked example about 1.1 s: STT 350 ms, LLM 375 ms, TTS 100 ms plus edge/buffering. — [Twilio](https://www.twilio.com/en-us/blog/developers/best-practices/guide-core-latency-ai-voice-agents)
- Pipecat open STT benchmark: final transcript median 307 ms after speaker stops; LLM is the long pole. — [AssemblyAI benchmark post](https://www.assemblyai.com/blog/real-time-stt-latency-benchmarks-voice-agents)
- Tool calls can be 30-80% of latency before first token. — [Deepgram guide](https://deepgram.com/learn/real-time-voice-ai-stack-agents-architecture-guide)
- Batch diarized STT options: `gpt-4o-transcribe-diarize` $0.006/min (shutdown 26 Feb 2027 per third party); ElevenLabs Scribe v2 batch up to 32 speakers; AssemblyAI async with speaker labels. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing); [Fora Soft](https://www.forasoft.com/blog/article/openai-realtime-api-pricing); [Stork](https://www.stork.ai/blog/elevenlabs-speech-to-text-scribe-2026)

### Inferences
- If each actor has their own recorded track, batch STT per track (no diarization needed) plus timestamp merge gives the cleanest role transcript; use diarization only for a single shared recording, then let the LLM map Speaker A/B to doctor/patient.
- Feedback: send the merged transcript, the case briefing and a rubric (e.g. Calgary-Cambridge items, which questions were asked/missed, open vs closed questions, empathy statements) to a strong text LLM with structured JSON output; render on both phones. Include the list of hints given, so the doctor student sees where the briefing had gaps.
- Speed tricks: (1) call the LLM on stable interim transcripts and cancel if the final differs; (2) at session start, pre-generate answers to the 30 most common history questions consistent with the briefing and cache their TTS audio, so frequent hints play in about 300 ms; (3) push the note JSON first.

### Gaps
- Independent latency measurements for specific 2026 small LLMs (TTFT) were not collected.

## 6. Privacy note for Europe (short)

### Takeaway
EU processing is available from OpenAI (EU data residency projects, `eu.api.openai.com`, +10% uplift), AssemblyAI (EU streaming endpoint), and ElevenLabs/LiveKit mainly on Enterprise/Scale tiers. Do not use Gemini's free tier for voice data, because Google may use free-tier content to improve products.

### Cited Findings
- OpenAI: EU residency set at project creation, requests via `eu.api.openai.com`, eligible endpoints with zero data retention; ZDR needs approval. The `/v1/realtime` row in the retention table appears to show no training, 30-day abuse monitoring (column headers not fully confirmed). — [OpenAI data residency](https://developers.openai.com/api/docs/guides/data-residency.md); [OpenAI your data](https://developers.openai.com/api/docs/guides/your-data?article_id=8510); [OpenAI EU announcement](https://openai.com/index/introducing-data-residency-in-europe/)
- Gemini API free tier: content used to improve products. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- AssemblyAI EU streaming endpoint. — [AssemblyAI real-time docs](https://www.assemblyai.com/docs/api-reference/real-time)
- ElevenLabs EU residency and zero retention Enterprise-gated (third-party). — [getmacha](https://www.getmacha.com/blog/elevenlabs-agents-complete-guide)
- LiveKit region pinning only on Scale/Enterprise; DPA on all plans. — [LiveKit pricing](https://livekit.com/pricing)

### Inferences
- For the hackathon: use synthetic cases, tell participants that voice is processed by US/EU vendors, delete recordings after feedback. For production: EU-resident STT (AssemblyAI EU, or OpenAI EU project), Vertex AI EU region for Gemini [unverified region list], DPA with each vendor.

### Gaps
- Deepgram EU endpoint and Gemini Live EU regions not verified.

## 7. Recommended architecture

### Takeaway
(a) Hackathon: two phone browsers -> one Node/Python WebSocket server; per-phone streaming STT (role = which phone); on each doctor final transcript a fast LLM with structured output decides hint or null; streaming TTS sent only to the patient socket plus JSON note; record both tracks; after session batch STT + LLM feedback. (b) Production: same logic as a LiveKit Agents worker in a LiveKit room (WebRTC, native apps via React Native/Swift/Flutter SDKs), patient-only hint track, notes via text streams/RPC, EU-resident vendors.

### Cited Findings
- LiveKit Build plan free: 1,000 agent minutes, 5 concurrent sessions. — [LiveKit pricing](https://livekit.com/pricing)
- Gemini API free tier for Live models (not for privacy-sensitive use). — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- Ultravox 30 free minutes. — [Micdrop](https://micdrop.dev/blog/top-speech-to-speech-apis-voice-agents)
- Cost references: live STT $0.017/min (OpenAI `gpt-realtime-whisper`/`gpt-live-transcribe`), AssemblyAI streaming $0.15/h + $0.12/h diarization, Deepgram Flux about $0.0065-0.0077/min; batch `gpt-transcribe` $0.0045/min. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing); [AssemblyAI](https://assemblyai.com/blog/streaming-diarization-major-upgrade); [Cartesia](https://www.cartesia.ai/learn/deepgram-pricing)

### Inferences
**(a) 24 h hackathon, 2-4 devs**
1. Clients: one web page (PWA-style), role chosen at start; `getUserMedia` with echoCancellation/noiseSuppression; AudioWorklet -> PCM16 16 kHz frames over WebSocket; "tap to start" unlocks audio; Wake Lock.
2. Server (Node or Python FastAPI): per client socket, open a streaming STT connection (Deepgram Flux, AssemblyAI Universal-Streaming, or OpenAI `gpt-realtime-whisper`); tag segments with role; maintain transcript.
3. Hint engine: on doctor end-of-turn (or stable interim), call a fast LLM with briefing + transcript; JSON output `{hint: string|null}`, max about 12 words, first person. If not null: send `{"type":"note","text":...}` to patient socket, then stream TTS (ElevenLabs Flash/Cartesia/OpenAI `gpt-4o-mini-tts`) audio chunks to patient socket only. Cancel if patient starts speaking.
4. Precompute cache of likely Q/A + TTS at session start.
5. Record raw PCM per role; after session batch STT per track and LLM feedback rubric.
6. Team split: frontend audio capture/playback; server + STT; hint prompt/LLM + TTS; feedback page. Expected hint latency about 0.8-1.2 s (cache hits faster).
7. Fallback if two-phone bleed is bad: single phone on the table + streaming diarization (AssemblyAI `speaker_label`), LLM maps speakers to roles.
- Optional "S2S shortcut" (not preferred): OpenAI Realtime on the patient phone only with `create_response: false` and manual `response.create`; quick demo, but weaker roles and higher cost.

**(b) Production**
- LiveKit Cloud (or self-hosted LiveKit) room per station; LiveKit Agents worker subscribing to both participant tracks; per-track STT; patient-only hint track (subscription permissions); notes via text stream/RPC to the patient identity; Egress recording per track; batch diarization/feedback job; EU region pinning (Scale plan) and EU-resident STT/LLM; native apps with React Native/Flutter/Swift SDKs; evaluation harness for hint precision (false-positive hints are the main UX risk).

### Gaps
- Hackathon credit programs (OpenAI, Google, ElevenLabs, Deepgram startup credits) for Nov 2026 were not verified in this session; only standing free tiers above are confirmed. [unverified] Deepgram has historically offered $200 free credit on signup and AssemblyAI a free credit for new accounts.
