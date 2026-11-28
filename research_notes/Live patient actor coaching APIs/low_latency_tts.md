# Low-latency TTS for whispering short hints into one earbud (state: 28 Nov 2026)

Scope: 5 to 20 word English hints, streamed from an LLM, played to the "patient" student's earbud; target under 300 ms from text to first audio. Research done 2026-11-28 with ~21 tool calls; many numbers are vendor claims; the best independent latency source found is the Voice Arena P50 TTFA table as reproduced by Digital Applied (read 25 Sep 2026, so 2 months old). Artificial Analysis itself ranks by Elo (quality), and secondary sources disagree on whether it publishes TTFA.

## 1. Cloud streaming TTS: models, TTFA, streaming, price, free tiers

### Takeaway
Several vendors now deliver first audio in roughly 100 to 350 ms measured end-to-end (Speechify Simba 3.2 123 ms, Inworld Realtime TTS 2 169 ms, Gradium 236 ms, Cartesia Sonic-3.5 250 ms, Cartesia Sonic-3.6 341 ms), while OpenAI gpt-4o-mini-tts (812 ms) and Gemini Flash TTS (890 ms) are too slow for this use. For a hackathon, Deepgram Aura-2 ($200 free credit, no card), ElevenLabs Flash v2.5 / v4 Turbo, Cartesia Sonic and Inworld are the practical picks.

### Cited Findings

Independent measurements (Voice Arena US English, P50 time to first audio, read 25 Sep 2026, via Digital Applied)
- Speechify Simba 3.2: 123 ms; Inworld Realtime TTS 2 (preview): 169 ms; Gradium TTS: 236 ms; Cartesia Sonic-3.5: 250 ms; Smallest Lightning 3.1 Pro: 264 ms; Fish Audio S2 Pro: 267 ms; Fish Audio S2.1 Pro: 283 ms; Cartesia Sonic-3.6: 341 ms; xAI Grok TTS: 354 ms; Azure Dragon HD Omni: 485 ms; Murf Falcon 2: 528 ms; ElevenLabs v3: 588 ms; OpenAI gpt-4o-mini-tts: 812 ms; Gemini 3.1 Flash TTS: 890 ms. Gemini 3.8 Flash / Flash-Lite TTS and ElevenLabs v3 Conversational: "not measured". — [Digital Applied, Sep 2026, updated 17 Nov 2026](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced)
- The same article states Artificial Analysis publishes no TTFA for TTS — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced); contradicted by reports that Artificial Analysis added a TTFA metric (median 376 ms across 65 streaming models, 2.0 s across 20 non-streaming models), undated — [AlphaSignal](https://alphasignal.ai/news/artificial-analysis-tracks-how-fast-voice-ai-actually-starts-speaking). Could not verify directly.
- Vapi Humanness Index: Cartesia Sonic 3 median first audio 166 ms including network — [Vapi Humanness Index](https://humannessindex.vapi.ai/models/cartesia-sonic-3) (via search snippet)

Quality (Artificial Analysis Speech Arena Elo, 25-28 Sep 2026)
- Eleven v4 1319 (added 28 Sep, $80/1M chars); Cartesia Sonic 3.6 1279 ($49/1M); Gemini 3.8 Flash TTS 1265 ($16.49/1M); Qwen-Audio-3.0-TTS-Plus 1259; Inworld Realtime TTS-2 1246 ($20.83/1M); Speechify Simba 3.2 1239 ($6.58/1M); Inworld Realtime TTS-2 Flash 1210 ($10.42/1M); ElevenLabs v3 Conversational 1196 ($50/1M); Cartesia Sonic 3.5 1185; Eleven v3 1169 ($100/1M); Kokoro 82M (open) 1063. — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced)

Cartesia
- Current model IDs: `sonic-3.6` (tracks latest stable), snapshot `sonic-3.6-2026-08-27`, `sonic-preview` (beta); older: `sonic-3`, `sonic-2`, `sonic-turbo`, `sonic`. Sonic 3.6 is "fully backwards compatible" with 3.5 and adapts pacing and intonation to emotional context without SSML. — [Cartesia docs: TTS models](https://docs.cartesia.ai/build-with-cartesia/tts-models)
- Vendor latency claim "sub-90ms"; Sonic 3 changelog listed ~190 ms median at release (27 Oct 2025) — [invideo summary](https://invideo.io/blog/cartesia-sonic-ai-voice/), [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced)
- Pricing: 1 credit per character; Pro $5/month for 100K credits (~$50/1M); Scale $299 for 8M credits (~$37/1M) — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced), [eesel](https://www.eesel.ai/blog/cartesia-sonic-3-pricing)
- Controls: `generation_config` per request; speed 0.6 to 1.5, volume 0.5 to 2.0, emotion string (English only); treated as guidance, not strict — [Cartesia docs: volume, speed, emotion](https://docs.cartesia.ai/build-with-cartesia/sonic-3/volume-speed-emotion). Pipecat notes controls on sonic-3.5 may be less effective because the model relies on context — [Pipecat docs](https://docs.pipecat.ai/server/services/tts/cartesia)
- Integrations exist for LiveKit and Pipecat — [LiveKit Cartesia plugin](https://docs.livekit.io/agents/models/tts/cartesia/)

ElevenLabs
- Model table (median latency excluding network): `eleven_v4_turbo` ~100 ms (first recommended for low latency, audio tags); `eleven_v3_conversational` ~165 ms (audio tags); `eleven_flash_v2_5` ~100 ms, 32 languages, 40,000 chars/request, 50% lower price per character; `eleven_flash_v2` ~135 ms, English only; `eleven_v4` and `eleven_v3` no latency stated (v3: 5,000 chars/request). `eleven_turbo_v2_5` and `eleven_turbo_v2` deprecated. — [ElevenLabs models docs](https://elevenlabs.io/docs/overview/models)
- Note: older ElevenLabs material says Flash is ~75 ms model inference "+ application & network latency" — [ElevenLabs blog: Meet Flash](https://elevenlabs.io/blog/meet-flash), [ElevenLabs latency docs](https://elevenlabs.io/docs/eleven-api/concepts/latency). The current models page now says ~100 ms for Flash v2.5.
- Prices: Eleven v4 $0.08/1K chars (launch discount ended 12 Oct 2026); Eleven v4 Turbo $0.04/1K chars, vendor claim ~150 ms to first audible speech; v3 Conversational $0.05 then $0.04/1K chars; Eleven v3 $0.10 then $0.08/1K — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced)
- ElevenLabs offers a US-only base URL to avoid global routing latency — (search snippet of) [ElevenLabs latency optimization](https://elevenlabs.io/docs/eleven-api/guides/how-to/best-practices/latency-optimization.md)

Deepgram
- Aura-2 $0.030/1K chars PAYG, $0.027 Growth; Flux TTS $0.045 / $0.0405; Aura-1 $0.015 / $0.0135. Free $200 credit, no expiry, no credit card. No TTS latency claim on the pricing page. — [Deepgram pricing](https://deepgram.com/pricing)
- Aura-2 available via REST and WebSocket (May 2025) — [Deepgram changelog](https://developers.deepgram.com/changelog/2025/5/14); marketing claim "sub-200ms" TTFB — [Deepgram TTS page](https://deepgram.com/text-to-speech)

OpenAI
- gpt-4o-mini-tts: built on GPT-4o mini, input max 2,000 tokens — [OpenAI model page](https://developers.openai.com/api/docs/models/gpt-4o-mini-tts); price $0.60/1M text tokens in, $12/1M audio tokens out — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced) (others list $10/1M; unresolved). Measured TTFA 812 ms P50 (Voice Arena) — same source.
- Secondary source (18 Oct 2026) says tts-1, tts-1-hd and gpt-4o-mini-tts snapshots shut down 6 Jan 2027, replacement gpt-realtime-2.1-mini — search result only; NOT verified against OpenAI's deprecation page.

Inworld
- Realtime TTS 1.5 Mini: <130 ms P90 first chunk; 1.5 Max: <250 ms P90; WebSocket streaming — [Inworld docs](https://docs.inworld.ai/docs/tts/tts.md). Launch post (21 Jan 2026): Mini $0.005/min, Max $0.01/min (~$5 / $10 per 1M chars) — [Inworld blog](https://inworld.ai/blog/introducing-inworld-tts-1-5)
- Newer Realtime TTS-2 / TTS-2 Flash: $25 / $15 per 1M chars PAYG; measured 169 ms P50 TTFA for TTS 2 preview — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced). Price sources conflict ($5 to $50/1M depending on page/reseller).

Rime
- Mist v1/v2 retire 3 Dec 2026 (WebSocket clients must switch manually); Mist v3 (`mistv3`) GA April 2026, "TTFB well below 100ms"; Coda (`coda`) flagship since 19 May 2026; Arcana retired from cloud API 15 Aug 2026, routed to Coda; cloud adds ~25-50 ms network RTT in continental US; JSON WebSocket `wss://users-ws.rime.ai/ws3`. Pricing not on changelog. — [Rime changelog](https://docs.rime.ai/docs/changelog)

Hume
- Octave 2 launched (blog dated 21 Jan 2026; aggregator says Oct 2025, conflict), vendor claim <200 ms — [Hume blog](https://hume.ai/blog/octave-2-launch) (via search); overage $0.15 falling to $0.05 per 1K chars — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced)

Google
- Gemini 3.8 Flash TTS: $0.50/M text in, $9/M audio out until 31 Dec 2026 (doubles from 1 Jan 2027); Gemini 3.8 Flash-Lite TTS $0.50/$6. Not latency-measured; Gemini 3.1 Flash TTS measured 890 ms P50 — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced)
- Forum anecdotes of Gemini 3.1 Flash TTS preview taking 10-20 s with personal keys — [Google AI forum](https://discuss.ai.google.dev/t/3-1-flash-tts-preview-streaming-latency/176050)

Microsoft / others
- Azure: MAI-Voice-2 "starts at $22 per 1M characters"; Azure Dragon HD Omni measured 485 ms P50 — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced)
- Speechify Simba 3.5 (launched 21 Oct 2026): $15/$12/$10 per 1M chars after intro pricing ended 21 Nov; Simba 3.2 Elo 1239 and fastest measured TTFA 123 ms — same source
- Others with prices: xAI Grok Voice TTS $15/1M; Fish Audio S2.1 Pro $15/1M UTF-8 bytes; MiniMax Speech 2.8 HD/Turbo $100/$60; Mistral Voxtral TTS $0.016/1K (non-commercial weights); Murf Falcon 2 $10/1M; Smallest Lightning V3.1 Pro $19.50/1M — same source

### Inferences
- With LLM token streaming, the vendor's text-input streaming (WebSocket where you push text chunks and flush) matters as much as TTFA. ElevenLabs, Cartesia, Deepgram, Inworld and Rime all offer WebSocket TTS per the sources above; for 5 to 20 word hints it is usually simpler and nearly as fast to wait for the full hint (an LLM emits 20 words in roughly 100 to 300 ms) and send one request with flush.
- Realistic end-to-end on a phone with AirPods: LLM first token + full hint (~300-800 ms) + TTS TTFA (120-350 ms) + network/client buffer (30-100 ms) + Bluetooth (~150-250 ms). The "300 ms after text exists" target is reachable for the TTS leg only with the fastest vendors and wired or low-latency output.
- OpenAI gpt-4o-mini-tts and Gemini TTS should be excluded on latency grounds.
- Premium-quality differences (Elo) matter little for a 10-word whispered hint; clarity, speed control and TTFA matter more.

### Gaps
- Free tiers for ElevenLabs, Cartesia, Inworld, Rime, Hume were not verified this session (only Deepgram's $200 credit was confirmed). Hackathon credit programs not found.
- Rime and Hume current prices not verified. Kyutai's own streaming TTS (text-streaming DSM model) and Gradium (measured 236 ms) details not researched; PlayHT status not checked.
- Official SDK lists per vendor (web/iOS/Node/Python) not verified in this session.
- Measured TTFA for Deepgram Aura-2, ElevenLabs Flash v2.5 / v4 Turbo, Inworld 1.5 Mini, Rime Mist v3 from an independent source was not found.
- Azure Neural TTS (classic voices) and Google Chirp 3 HD latency/speaking-rate details not found.

## 2. On-device TTS (near-zero network latency)

### Takeaway
On-device options remove the network leg, but quality and cold-start vary. Kokoro 82M (Apache 2.0, Elo 1063) runs 0.3 to 0.6x real-time on recent iPhones; Kyutai Pocket TTS claims ~200 ms first chunk on a MacBook Air M4 CPU but an independent desktop benchmark measured ~1.7 s. System voices (AVSpeechSynthesizer, Android TTS, Web Speech) are instant-ish and intelligible but robotic; good enough as fallback for a 10-word hint.

### Cited Findings
- Kyutai Pocket TTS (100M params): "~200ms to get the first audio chunk", ~6x real-time on MacBook Air M4 with two CPU cores (self-reported) — [kyutai-labs/pocket-tts GitHub](https://github.com/kyutai-labs/pocket-tts)
- Picovoice benchmark on desktop Ryzen 7: Pocket TTS 1,713 ms first-token latency vs Picovoice Orca 106 ms (different metric) — [Picovoice TTS benchmark](https://picovoice.ai/docs/benchmark/tts/)
- Community LiteRT port of Pocket TTS for phones exists (experimental) — [Hugging Face Pocket-TTS-LiteRT](https://huggingface.co/mlboydaisuke/Pocket-TTS-LiteRT)
- Kokoro on iPhone: FP32 ~0.6 RTF on iPhone 13 Pro after weights load — [HF discussion](https://huggingface.co/hexgrad/Kokoro-82M/discussions/18); kokoro-ios ~3.3x faster than real-time on iPhone 13 Pro after warm-up — [kokoro-ios](https://awesome.ecosyste.ms/projects/github.com%2Fmlalma%2Fkokoro-ios); CoreML port ~702 ms for 3 s audio on iPhone 15 Pro Max, 1,383 ms on iPhone 12 Pro — [kokoro-coreml](https://huggingface.co/mattmireles/kokoro-coreml)
- Kokoro 82M v1.0: Apache 2.0, Elo 1063, hosted at $0.62-0.65/1M chars — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced)
- AVSpeechUtterance.rate is bounded by AVSpeechUtteranceMinimumSpeechRate / Maximum constants — [Apple docs](https://developer.apple.com/documentation/avfaudio/avspeechutterance/rate.md); anecdotal multi-second startup lag when switching voices on iOS 15/16 — [Apple forum](https://developer.apple.com/forums/thread/715339)

### Inferences
- Kokoro produces whole sentences, not true streaming; for a 10-word hint (~2.5 s audio) on iPhone 15-class hardware, expect roughly 0.5 to 0.9 s before audio unless chunked by clause, so it is not faster than the best cloud APIs on a phone. On a laptop with GPU/Apple Silicon it is faster.
- System TTS (AVSpeechSynthesizer with an Enhanced/Premium voice, Android TextToSpeech, Web Speech speechSynthesis) is the lowest-latency, zero-cost fallback once the voice is warmed up (pre-speak an empty/silent utterance at session start). Intelligibility for short factual hints is adequate; naturalness is lower.

### Gaps
- No measured first-audio latency found for AVSpeechSynthesizer premium voices, Android TTS, or Safari speechSynthesis; Piper not researched. Whether Safari speechSynthesis can use Personal Voice / premium voices not verified.

## 3. Speed control and whisper / calm styles

### Takeaway
Speed control is broadly available (Cartesia 0.6-1.5, Rime Prism 0.85-1.3, system TTS rate); a true "whisper" style is less standard: ElevenLabs v4 Turbo / v3 Conversational support audio tags (a whisper tag is likely but not confirmed on the models page), Cartesia has emotion and volume but no documented whisper. For intelligibility at low volume, a normal clear voice at 1.1-1.3x is better than a real whisper.

### Cited Findings
- Cartesia: speed 0.6-1.5, volume 0.5-2.0, emotion tags (English only), guidance not strict — [Cartesia docs](https://docs.cartesia.ai/build-with-cartesia/sonic-3/volume-speed-emotion); no whisper control found in search.
- ElevenLabs: `eleven_v4_turbo` and `eleven_v3_conversational` support "Audio tags for fine-grained control"; the page gives no tag list and no speed range — [ElevenLabs models](https://elevenlabs.io/docs/overview/models)
- Rime: Prism WebSocket `speed` 0.85 to 1.3; `speedAlpha` time scaling for Arcana on-prem — [Rime changelog](https://docs.rime.ai/docs/changelog)
- Apple AVSpeechUtterance.rate configurable — [Apple docs](https://developer.apple.com/documentation/avfaudio/avspeechutterance/rate.md)

### Inferences
- Whispered speech removes voicing and lowers intelligibility, especially masked by a nearby talker; the "discreet" effect is better obtained by low playback volume in an in-ear earbud plus a calm, clear voice.
- Client-side speedup (Web Audio playbackRate or AVAudioUnitTimePitch) is a vendor-independent fallback for 1.2-1.3x.

### Gaps
- Not verified this session: ElevenLabs voice_settings speed range, OpenAI gpt-4o-mini-tts "instructions" style steering (e.g. "speak quietly"), Deepgram Aura-2 speed parameter, Inworld/Hume speed and style controls, Azure SSML whisper style.

## 4. Playback latency on the phone and Bluetooth

### Takeaway
Bluetooth output adds the largest fixed delay (AirPods Pro measured 144 ms, AirPods 2 178 ms, AirPods 1 274 ms in a 2019 tap-to-sound test that includes touch latency), comparable to TTS TTFA itself. Wired earbuds remove most of this.

### Cited Findings
- Stephen Coyle 2019 test (tap-to-sound): AirPods 1 274 ms, AirPods 2 178 ms, AirPods Pro 144 ms; Beats Studio3 ~250 ms, Sony WH-CH700N ~225 ms. Unpredictable sounds (not video) are where the latency is noticeable — [9to5Mac](https://9to5mac.com/2019/12/22/airpods-latency-test/), [MacRumors](https://www.macrumors.com/2019/12/23/airpods-pro-bluetooth-latency/). Old data (2019); no AirPods Pro 3 measurement found.

### Inferences
- Mobile web: decode streamed PCM (request raw PCM/linear16 from the TTS API rather than MP3) and schedule AudioBufferSourceNodes in an AudioContext created with `latencyHint: "interactive"`; added client latency is typically tens of ms. MediaSource with MP3/Opus adds more buffering (often 100 ms+). A WebRTC audio track (e.g. via LiveKit) adds jitter-buffer delay but handles network well. The AudioContext must be unlocked by a user gesture on iOS Safari.
- Native iOS: AVAudioEngine + AVAudioPlayerNode scheduling PCM buffers, with a small `setPreferredIOBufferDuration` (e.g. 5-10 ms), adds minimal latency.
- Wired earbuds (USB-C/Lightning adapter) cut ~150 ms and avoid all Bluetooth profile problems in section 5; a strong hackathon recommendation.

### Gaps
- No primary-source numbers found this session for Web Audio / MediaSource / WebRTC playback latency on iOS Safari, or for AVAudioEngine; values above are general engineering knowledge, unverified.

## 5. iOS / Bluetooth microphone routing problem

### Takeaway
There is no reliably documented way, especially in Safari, to record from the iPhone's built-in mic while keeping AirPods in high-quality A2DP output; developer reports show iOS may report the built-in mic but deliver AirPods mic audio, and Safari getUserMedia degrades AirPods output. Safest designs: record the doctor on a different device (or the patient's phone without earbuds connected), or use wired earbuds.

### Cited Findings
- Developer (iOS 18.4.1, iPhone 12 Pro Max) used `.playAndRecord` with `[.allowBluetoothA2DP, .defaultToSpeaker]` and `setPreferredInput(builtInMic)`; `currentRoute.inputs` showed built-in mic but audio was "clearly still coming from the AirPods microphone", heavily voice-processed; tried modes default/measurement/voiceChat; no replies, no Apple answer — [Apple forum 784318](https://developer.apple.com/forums/thread/784318)
- iOS 26 adds a high-quality, high-sample-rate Bluetooth recording option for capture apps (`bluetoothHighQualityRecording`, on supported AirPods) — [WWDC25 session 251](https://developer.apple.com/videos/play/wwdc2025/251/?time=1005). This concerns AirPods as input, not the built-in mic.
- Related thread: "Record on built in mic and simultaneously playback processed audio on AirPods" — [Apple forum 741513](https://developer.apple.com/forums/thread/741513) (not read in full)
- A2DP-to-HFP switch can block AVAudioSession 20-36 s on iOS 27.0.1 with AirPods Spatial Audio (report) — [Apple forum 853278](https://developer.apple.com/forums/thread/853278)
- Safari: April 2026 WebKit report: activating the mic via getUserMedia degrades AirPods output ("tinny", static/crackle), expected to improve with `{echoCancellation: false}` — [WebKit bug 311451](https://bugs.webkit.org/show_bug.cgi?id=311451) (via search snippet); session stays in play-and-record after the mic closes; reports of inconsistent switching between built-in and AirPods mic; Oct 2026 report of crackling playback with echoCancellation: true on iOS 27 — [WebKit Bugzilla search results, e.g. bug 326286](https://bugs.webkit.org/show_bug.cgi?id=326286). These are user reports.

### Inferences
- Native iOS best attempt: category `.playAndRecord`, options `[.allowBluetoothA2DP]` only (omit `.allowBluetooth`/HFP so the earbuds cannot become the input), mode `.default` or `.measurement`, then `setPreferredInput` to the built-in mic port after activation; verify on device, since the forum report shows it can fail.
- Leakage of hint audio into the phone mic is negligible with an in-ear earbud at low volume, especially if the mic is on another device; echo cancellation can be disabled.
- Architecture that sidesteps the issue: the doctor's speech is captured by the doctor's phone or a laptop (which also runs STT/LLM), and the patient's phone only plays hints. Or use wired earbuds.

### Gaps
- No confirmed working recipe (Apple-endorsed) for built-in-mic + AirPods-A2DP on iOS 26/27; Android behaviour not researched; Chrome on iOS uses WebKit so same constraints (inference).

## 6. Tricks: pre-generation, caching, earcons, early first sentence

### Takeaway
Since each case has a fixed patient script, most hints can be pre-generated and cached before the session, giving near-zero TTS latency; only novel hints need live TTS.

### Cited Findings
- No source-backed findings gathered specifically on these tricks this session. Supporting numbers: Kokoro hosted at ~$0.62/1M chars and Deepgram Aura-2 at $0.030/1K chars make bulk pre-generation of a few hundred hints cost cents — [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced), [Deepgram pricing](https://deepgram.com/pricing)

### Inferences
- Pre-generate audio for each case's likely facts (medication, pain, history) at case load; play locally by key chosen by the LLM (classification is faster than generation).
- Keep a warm WebSocket open to the TTS provider; send the hint with flush as soon as the first clause is complete; play a 50-100 ms soft earcon to prime attention, which also masks Bluetooth wake-up.
- Prompt the LLM to emit the hint first (no preamble) and keep it under 12 words; at 1.2x speed this is ~2-3 s of audio.
- Keep the Bluetooth link active (play near-silent audio) to avoid earbud wake-up delay; unverified.

### Gaps
- Bluetooth wake-up delay after silence and earcon effectiveness not sourced.

## 7. Recommendation and ranking for this use case

### Takeaway
Hackathon: Deepgram Aura-2 or ElevenLabs Flash v2.5 / v4 Turbo over a warm WebSocket, plus pre-generated cached hints and system TTS as fallback, wired earbuds if possible. Best quality at low latency: Inworld Realtime TTS 2 (169 ms measured, Elo 1246) or Cartesia Sonic 3.5/3.6 (250/341 ms, Elo 1185/1279), with ElevenLabs v4 Turbo as the quality leader by vendor claim.

### Cited Findings
- Basis: TTFA and Elo from [Digital Applied](https://www.digitalapplied.com/blog/best-text-to-speech-models-september-2026-ranked-priced); ElevenLabs latencies from [ElevenLabs models](https://elevenlabs.io/docs/overview/models); Deepgram free credit from [Deepgram pricing](https://deepgram.com/pricing); Cartesia controls from [Cartesia docs](https://docs.cartesia.ai/build-with-cartesia/sonic-3/volume-speed-emotion); Inworld latencies from [Inworld docs](https://docs.inworld.ai/docs/tts/tts.md).

### Inferences (ranking, author's judgement)
1. Inworld Realtime TTS 2 / 1.5 Mini: fastest measured high-quality option (169 ms P50; Mini <130 ms P90 vendor), cheap ($5-25/1M).
2. Cartesia Sonic 3.5 / 3.6: 250 / 341 ms measured, top-tier Elo, explicit speed (0.6-1.5) and volume controls, mature WebSocket and LiveKit/Pipecat plugins.
3. ElevenLabs Flash v2.5 / v4 Turbo: ~100 ms model latency (vendor), broad SDKs, audio tags on v4 Turbo; no independent TTFA found for these models.
4. Deepgram Aura-2: sub-200 ms claim, $0.030/1K, $200 free credit with no card: easiest for a 24 h hackathon; clear "professional" voices suit intelligibility.
5. Speechify Simba 3.2/3.5: fastest measured (123 ms) and cheap; less common in voice-agent tooling.
6. Rime Mist v3: <100 ms TTFB claim, speed control; verify pricing.
7. On-device system TTS: instant fallback, lower quality. Kokoro/Pocket TTS: interesting but not faster than cloud on a phone.
Not recommended: OpenAI gpt-4o-mini-tts (812 ms), Gemini TTS (890 ms+), ElevenLabs v3 (588 ms).

### Gaps
- Ranking is based on mostly two-month-old measurements and vendor claims; a 30-minute bake-off from the actual venue network is advisable.
