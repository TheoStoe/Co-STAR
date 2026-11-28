# Fastest LLM APIs for very short live in-character hints (state: 28 Nov 2026)

Scope: the "hint step" of a live medical-student role-play app. Doctor speaks, transcript goes to an LLM, the LLM returns either NO_HINT or a 1-sentence in-character line (about 15-35 output tokens) for the patient actor's earbud and phone. Prompt is small (patient profile + system prompt + transcript, roughly 2-5k tokens).

Important methodological caveat for all speed numbers: Artificial Analysis (AA) pages read on 28 Nov 2026 no longer show a plain "TTFT on a short prompt" figure in text. They now show "Time to first answer token" (includes thinking time, measured on their agentic Intelligence Index tasks), "Time per task" and output speed. Those first-answer-token numbers (several seconds) are NOT what a 3k-token, thinking-off, 30-token hint call will see. Short-prompt TTFT with thinking off/minimal is typically far lower, but I could not verify current per-model figures for it. Treat any sub-second TTFT number below as unverified unless a source is given.

## 1. Speed and price of the fastest current options

### Takeaway
For raw speed on a tiny output, the specialist-hardware hosts lead: Cerebras gpt-oss-120b (~3,000 tok/s listed; AA measured ~1,735 tok/s) and Groq gpt-oss-20b (~1,000 tok/s) / gpt-oss-120b (~500 tok/s). Among frontier-lab small models, Gemini 3.5 Flash-Lite (~303 tok/s on AA, thinking default "minimal") and Claude Haiku 5.5 (~217-245 tok/s on AA) are fastest; GPT-6 Luna is cheapest-tier OpenAI with reasoning effort "none". With a 30-token output, output speed matters little (30 tokens = 10 ms at 3,000 tok/s, ~100-140 ms at 220-300 tok/s); TTFT and network round trip dominate.

### Cited Findings

Groq (models page, read 28 Nov 2026) — [Groq models](https://console.groq.com/docs/models)
- Production: `openai/gpt-oss-120b` 500 tok/s, $0.15 in / $0.60 out per 1M, 131k context; `openai/gpt-oss-20b` 1,000 tok/s, $0.075 / $0.30; `llama-3.1-8b-instant` 560 tok/s and `llama-3.3-70b-versatile` 280 tok/s, both now "Contact Sales (Enterprise)" pricing (no self-serve price shown). — [Groq models](https://console.groq.com/docs/models)
- Preview: `qwen/qwen3.8-27b` 450 tok/s, $0.80 / $4.00; `meta-models/muse-spark-open` 350 tok/s and `minimaxai/minimax-m2.7` 260 tok/s (enterprise pricing); `canopylabs/orpheus-v1-english` TTS $22 per 1M characters; Whisper large-v3-turbo STT $0.04/hour. — [Groq models](https://console.groq.com/docs/models)
- No Kimi model is listed on Groq's models page as of 28 Nov 2026 (the old Kimi K2 listing is gone). — [Groq models](https://console.groq.com/docs/models)

Cerebras
- Shared inference lists only `gpt-oss-120b` (~3,000 tok/s, 65k context free / 131k paid) and `qwen-3.8-27b` (~1,850 tok/s); other families only via Dedicated Inference. — [Cerebras models overview](https://inference-docs.cerebras.ai/models/overview)
- Price gpt-oss-120b $0.35 in / $0.75 out per 1M; Qwen 3.8 27B $0.99 / $1.49 (aggregator, not official page; official pricing page tables did not render). — [deai.org Cerebras pricing](https://www.deai.org/news/cerebras-inference-pricing), [Activepieces](https://www.activepieces.com/blog/cerebras-api-pricing-2026-all-models-and-plan-limits)
- AA 72-hour median for Cerebras gpt-oss-120b: 1,734.5 output tok/s (as of 2026-10-20, via aggregator). — [verticalapi Groq vs Cerebras](https://verticalapi.com/vs/groq-vs-cerebras/)
- Cerebras free access is now a one-time $5 credit (needs payment method, expires after 30 days), "not intended for production use". — [Cerebras pricing](https://www.cerebras.ai/pricing)

AA provider comparison for gpt-oss-120b (reasoning "high", agentic tasks, 5-day average, page updated ~26 Nov 2026), time to first answer token: Cerebras 1.80 s, Groq 4.81 s, SambaNova 5.04 s, Google Vertex 6.31 s, Azure 8.46 s, Amazon Bedrock 14.21 s; time per task: Cerebras 0.9 min, SambaNova 3.0, Groq 3.2. Cerebras blended price $0.39/1M per AA FAQ. — [AA gpt-oss-120b providers](https://artificialanalysis.ai/models/gpt-oss-120b/providers)
- Ranking (Cerebras > Groq ≈ SambaNova > hyperscalers) is the useful signal; absolute seconds include long reasoning and are not short-prompt TTFT.
- AA leaderboard first-answer-token: gpt-oss-20b (low) 1.23 s; Llama 4 Scout 1.13 s; Llama 4 Maverick 1.31 s; Llama 3.3 70B 2.31 s. — [AA models leaderboard](https://artificialanalysis.ai/leaderboards/models)

SambaNova: only appears in the AA gpt-oss-120b provider table above (5.04 s first answer token, $0.49 per task). I did not verify SambaNova's current model list or prices.

Google Gemini (official pricing page, read 28 Nov 2026) — [Gemini API pricing](https://aistudio.google.com/docs/pricing)
- `gemini-3.5-flash-lite`: $0.30 in / $2.50 out; cache read $0.03; storage $1.00/h.
- `gemini-3.1-flash-lite`: $0.25 / $1.50 (audio in $0.50); cache $0.025.
- `gemini-2.5-flash-lite`: $0.10 / $0.40; cache $0.01.
- `gemini-3.8-flash` ("most intelligent Flash") and `gemini-3.6-flash`: $0.75 / $3.75 now, rising to $1.50 / $7.50 on 1 Jan 2027; cache $0.075.
- `gemini-2.5-flash` is deprecated and routes to `gemini-3.5-flash-lite` on 1 Dec 2026.
- Thinking: 3.5 and 3.1 Flash-Lite support minimal/low/medium/high, default **minimal** ("near-off thinking, lowest latency"); no fully-off setting documented. 3.8 Flash supports only low/medium/high (default medium), no minimal. — [Gemini thinking docs](https://aistudio.google.com/docs/thinking)
- AA: Gemini 3.5 Flash-Lite (released 21 Jul 2026) output speed 303 tok/s, time to first answer token 4.47 s (class median 8.73 s), blended $0.33/1M. — [AA Gemini 3.5 Flash-Lite](https://artificialanalysis.ai/models/gemini-3-5-flash-lite); an aggregator citing AA (Oct 2026) says 414 tok/s — conflicting, [benchleader / search snippet](https://www.benchleader.com/stats/llm-speed)
- AA (Aug 2026): Gemini 3.5 Flash 267.8 tok/s, Gemini 3.6 Flash 230.4 tok/s (possibly out of date). — [ciad.cz citing AA](https://ciad.cz/en/comparisons/ai-model-speed-benchmark-tokens-per-second-and-latency-august-2026/)

Anthropic Claude Haiku 5.5 (verified: model id `claude-haiku-5-5` exists, released 7 Oct 2026) — [Haiku 5.5 overview](https://platform.claude.com/docs/en/models/haiku-5-5/overview)
- Price: $0.10 in / $0.50 out per 1M for prompts up to 100k tokens ($0.50 / $2.50 above). 5-min cache write $0.125, cache read $0.01. Minimum cacheable prompt 512 tokens. "Fastest" in Claude lineup. Adaptive thinking on by default, default effort `medium`; Anthropic's latency guide recommends `output_config: {effort: "low"}` as "the cheapest and fastest level". — [Haiku 5.5 overview](https://platform.claude.com/docs/en/models/haiku-5-5/overview), [Reduce latency](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-latency)
- New tokenizer: same text is ~30% more tokens than on Haiku 4.5. — [Haiku 5.5 overview](https://platform.claude.com/docs/en/models/haiku-5-5/overview)
- AA: output speed 217 tok/s (low) to 245 tok/s (max); time to first answer token 7.19 s (low), 9.77 s (medium) on agentic tasks. — [AA Claude Haiku 5.5](https://artificialanalysis.ai/models/claude-haiku-5-5)
- Sonnet 5.5 ($2 / $10, "Fast") is the quality step-up. — [Models overview](https://platform.claude.com/docs/en/about-claude/models/overview)

OpenAI (official pricing, read 28 Nov 2026) — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- `gpt-6-luna`: $0.10 in / $0.01 cached / $0.50 out (cache write $0.125). Reasoning effort: none/low/medium (default)/high/xhigh/max; "minimal" not offered. Structured outputs and prompt caching supported. Fast mode at 2x price. EU data residency available; regional processing +10%. — [gpt-6-luna model page](https://developers.openai.com/api/docs/models/gpt-6-luna)
- `gpt-5.6-luna` $0.20 / $1.20; `gpt-5.4-mini` $0.75 / $4.50; `gpt-5.4-nano` $0.20 / $1.25; `gpt-5-nano` $0.05 / $0.40; `gpt-4.1-mini` $0.40 / $1.60. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- AA lists only "GPT-6 Luna Max" (65.18 s first answer token) — no AA speed figure found for Luna at effort none. — [AA leaderboard](https://artificialanalysis.ai/leaderboards/models)

Mistral / xAI (aggregators only, not verified on official pages)
- Mistral Small 4: $0.15 / $0.60 per 1M, 128k context. AA: "Mistral Small 4 Reasoning" 9.36 s first answer token, 1.6 min per task. — [anotherwrapper](https://anotherwrapper.com/llm-pricing/grok-4-fast/mistral-small-latest), [AA leaderboard](https://artificialanalysis.ai/leaderboards/models)
- xAI: "Grok 4 Fast" $0.20 / $0.50 per aggregators, but a July 2026 table says that slug was retired 15 May 2026 and redirects to Grok 4.3 at $1.25 / $2.50; Grok 4.7 is the current flagship (Sep 2026). Fast text model status unverified. — [awesomeagents pricing](https://awesomeagents.ai/pricing/llm-api-pricing-comparison/), [costbench](https://www.costbench.com/compare/mistral-ai-vs-xai-api/)

Short-prompt TTFT (weak sources)
- A 2026 guide claims Groq-hosted models have median TTFT under 80 ms (not primary, not verified). — [fast.io](https://fast.io/resources/fastest-ai-2026/)
- ElevenLabs' voice-agent budget uses LLM TTFT 250 ms at P50 as a realistic figure. — [ElevenLabs latency blog](https://elevenlabs.io/blog/voice-agent-latency-optimization)
- VerticalAPI (Apr 2026) measured GPT-4o ~820 ms p50 TTFT from cloud regions (older model). — via [NVIDIA FAQ / search summary](https://perspectives.nvidia.com/nemotron-speech/task/faq/what-end-to-end-latency-should-i-target-for-a-conversational-voice-agent-to-feel/)

### Inferences
- Ranking for this hint step (speed first, quality second): 1) Cerebras gpt-oss-120b (reasoning low); 2) Groq gpt-oss-20b / gpt-oss-120b (reasoning low); 3) Gemini 3.5 Flash-Lite (thinking minimal); 4) Claude Haiku 5.5 (effort low); 5) GPT-6 Luna (effort none); then Mistral Small 4. xAI not rankable (unverified).
- For in-character naturalness and instruction following ("say NO_HINT if covered"), Haiku 5.5 / Gemini Flash-Lite / Luna are likely better than gpt-oss-20b; gpt-oss-120b on Cerebras is the best speed/quality compromise. This is a judgment, not benchmarked for this task.
- Cost is negligible for a hackathon at any of these: ~3k input + 30 output tokens per call ≈ $0.0003-0.001 per call.
- gpt-oss models are reasoning models; set reasoning effort to low, otherwise reasoning tokens add hundreds of ms.

### Gaps
- No verified current short-prompt TTFT (thinking off, ~3k tokens in) per model/provider; AA's new metrics are agentic-task based. Teams should measure themselves from Germany (simple streaming timer script, p50/p95 over 50 calls).
- SambaNova model list/prices, Cerebras official prices, xAI fast-model id and price, Mistral official price: not verified on primary pages.
- Kimi on Groq: not listed any more; Kimi K3.1 Pro on AA shows 161 s first answer token (reasoning) — unsuitable.

## 2. Prompt caching, structured output, EU endpoints

### Takeaway
All main candidates support prefix caching, but vendors publish cost discounts, not TTFT numbers; with a ~3k-token prompt, caching saves cost more than latency. Use plain text with a leading NO_HINT sentinel rather than JSON mode. EU: OpenAI (gpt-6-luna EU data residency, +10%), Groq (Helsinki data center since July 2025), Claude via Bedrock / Google Cloud regional endpoints; Gemini EU regions via Vertex not verified here.

### Cited Findings
- Groq prompt caching: automatic, only for `openai/gpt-oss-20b`, `gpt-oss-120b`, `gpt-oss-safeguard-20b`; cached input 50% off; minimum prefix 128-1,024 tokens depending on model; expires after ~2 h unused (page inconsistent); says latency reduced "dramatically" but gives no numbers; hits not guaranteed. — [Groq prompt caching](https://console.groq.com/docs/prompt-caching)
- Claude Haiku 5.5: cache read 10% of input price ($0.01/1M), min 512 tokens, 5-min and 1-h cache writes. — [Haiku 5.5 overview](https://platform.claude.com/docs/en/models/haiku-5-5/overview)
- Gemini context caching: 3.5 Flash-Lite cache read $0.03/1M (10% of input) plus storage $1/h for explicit caches. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- OpenAI gpt-6-luna: cached input $0.01 (10%), cache write 1.25x. — [gpt-6-luna](https://developers.openai.com/api/docs/models/gpt-6-luna)
- AA reports a 90% cache discount for both Haiku 5.5 and Gemini 3.5 Flash-Lite in blended pricing. — [AA Haiku 5.5](https://artificialanalysis.ai/models/claude-haiku-5-5), [AA Flash-Lite](https://artificialanalysis.ai/models/gemini-3-5-flash-lite)
- Structured outputs: supported on gpt-6-luna; note "Chat Completions supports function calling only when reasoning effort is `none`". — [gpt-6-luna](https://developers.openai.com/api/docs/models/gpt-6-luna)
- EU: OpenAI regional processing / data residency +10% for models released on/after 5 Mar 2026; gpt-6-luna explicitly lists EU data residency. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing), [gpt-6-luna](https://developers.openai.com/api/docs/models/gpt-6-luna)
- Groq opened a European data center in Helsinki in July 2025 with Equinix, to reduce latency for European users (2025 data, possibly out of date; which models run there not stated). — [Groq Helsinki](https://groq.com/news/groq-launches-european-data-center-footprint-in-helsinki-finland)
- Claude: Bedrock offers regional endpoints ("guaranteed data routing") for Sonnet 4.5 and later; Claude on Google Cloud offers global, multi-region and regional endpoints. — [Claude models overview](https://platform.claude.com/docs/en/about-claude/models/overview)

### Inferences
- Put the static part (system prompt + patient briefing + rules) first and the growing transcript + facts ledger last so the prefix stays cacheable across calls. Keep the briefing ≥512 tokens (Claude) / ≥1,024 tokens (Groq worst case) to qualify.
- On fast hardware, prefill of ~3k tokens is tens of ms, so caching TTFT gains are likely small; the main latency levers are model/host choice, thinking off, and network distance (Germany to US adds roughly 100-150 ms round trip; general knowledge, not sourced here).
- JSON/constrained output adds tokens (braces, keys) and can delay usable streaming; a format like `NO_HINT` or `HINT: <line>` lets the client decide after the first token and pipe the rest straight to TTS.

### Gaps
- No vendor-published TTFT reduction from caching found (Groq, Anthropic, Google, OpenAI pages read gave none).
- First-call schema compilation latency for structured outputs not verified in this session.
- Cerebras caching and EU region; Gemini Developer API EU processing; Anthropic first-party EU inference: not verified.

## 3. Trigger logic patterns (when to hint)

### Takeaway
Production agent-assist systems run continuous intent/topic detection on the live transcript and fire suggestions via an orchestration/rules layer; research comparing triggers finds "LLM on every turn" expensive and "classifier first" fast but weaker when intent spans turns. For this app, the best latency pattern is one call per (eager) end of doctor turn that returns NO_HINT or the line, started speculatively on a preliminary end-of-turn signal and cancelled if the transcript changes.

### Cited Findings
- Beyond-RAG (arXiv 2410.10136) compares manual triggers, automatic (every turn: resource-intensive) and classifier-detected trigger points (fast, but degrades when user intent is spread over several turns); full LLM generation path reached 5.5+ s, Claude 3 Haiku 2.1-3.9 s (2024 models, out of date). — [arXiv 2410.10136](https://arxiv.org/pdf/2410.10136)
- AssemblyAI agent-assist guide: streaming STT turn by turn, NLP for entities/intent/topic flags, orchestration with a rules engine decides when to surface; real-time assist "around 300 ms"; one-second delays disrupt the conversation; does not specify partial vs final transcripts or debounce. — [AssemblyAI implementation guide](https://www.assemblyai.com/blog/how-does-real-time-agent-assist-work-an-implementation-guide)
- Vendor guidance: a suggestion must arrive before the agent has already answered; a late suggestion is worse than none. Twilio's Next Best Response targets sub-3 s. — [AssemblyAI blog](https://www.assemblyai.com/blog/real-time-agent-assist), [Twilio agent assist](https://www.twilio.com/en-us/blog/insights/agent-assist)
- LiveKit "preemptive generation": speculatively starts the LLM before end of turn is confirmed, enabled by default; only LLM runs early unless `preemptive_tts`; increases token usage; `max_speech_duration` default 10 s, `max_retries` 3; depends on STT emitting preflight transcripts (not all plugins do); a reported bug where cancellation fails and doubles cost. — [LiveKit docs](https://docs.livekit.io/agents/build/speech/), [LiveKit 1.5.4 release](https://community.livekit.io/t/released-livekit-agents-1-5-3-and-livekit-agents-1-5-4/887), [GitHub issue 4219](https://github.com/livekit/agents/issues/4219)
- Deepgram Flux: end-of-turn detection ~260 ms p50, cuts response latency 200-600 ms vs STT+VAD (vendor claim, Aug 2026). — [Deepgram architecture guide](https://deepgram.com/blog/real-time-voice-ai-stack-agents-architecture-guide)
- Interview copilots (Cluely-style): no primary technical docs; a competitor describes 1-3 s audio chunks plus a lightweight classifier watching for questions; independent reports of 5-10 s real latency vs advertised 300 ms (competitor-sourced, treat as unverified). — [Ophy](https://ophyai.com/how-does-an-ai-interview-copilot-work), [Final Round AI](https://www.finalroundai.com/blog/what-is-cluely-ai)

### Inferences (latency tradeoffs for the four options)
- (A) Every final doctor utterance, single call returning NO_HINT or line: latency = end-of-turn + 1 TTFT + ~30 tokens. Simplest, and NO_HINT is the first token, so "no hint" costs ~1 TTFT. Recommended baseline.
- (B) Speculative on partials/eager EOT, cancel on change: saves ~200-600 ms (the endpointing wait) at the cost of extra calls; cheap here because calls cost fractions of a cent. Use Deepgram Flux EagerEndOfTurn / LiveKit preflight, or a simple rule: fire when partial ends with "?" or a question word pattern and 300 ms silence.
- (C) Classifier first, then generator: adds a full extra round trip (2x TTFT) unless both run in parallel; only worth it if the classifier is local/tiny (e.g., a regex/embedding similarity against briefing facts). Can run in parallel with (A) as a guard.
- (D) Single call with NO_HINT option = (A). With 1,000+ tok/s hosts, letting the model decide and generate in one pass is effectively free.
- Add: a cooldown (do not hint if the patient actor has already started answering, detected from patient-side speech), and suppress hints for non-questions (greetings, instructions).
- Who is speaking matters: with two people in one room, use diarization or two phones/mics (one per actor) so only doctor utterances trigger.

### Gaps
- No primary engineering write-up from Cluely or sales-coaching vendors on trigger logic was found.
- No measured comparison of NO_HINT accuracy for classifier vs single-call LLM on a role-play task.

## 4. Speech-native alternatives (speech-to-speech / audio-in models)

### Takeaway
Current speech-to-speech models reach about 0.7-1.2 s time to first audio on AA's benchmark and ~1.9 s end-of-speech-to-reply in live-call tests, which is no faster than a well-tuned cascade (~0.7 s P50 per ElevenLabs). They are built to answer as the agent, not to silently decide NO_HINT and whisper to a third person, so a cascade (streaming STT + fast text LLM + TTS) fits this use case better.

### Cited Findings
- AA Big Bench Audio time to first audio: Gemini 3.8 Live 1.18 s (Extended Thinking High 1.35 s), GPT-Realtime-2.1 High 1.21 s, Gemini 3.1 Flash Live High 2.99 s, Grok Voice Think Fast 2.0 High 0.70 s. — [AA on X](https://x.com/ArtificialAnlys/status/2099977688991838597)
- AA: Gemini 3.8 Live costs $0.84 per hour of input audio (cheapest in its S2S index); Extended Thinking $3.50/h; GPT-Live-1 (Sol, low) $4.47/h. — [AA on X](https://x.com/ArtificialAnlys/status/2099977691172888709)
- Cekura live-call test: median caller-finished-to-reply Gemini 3.8 Live 1.91 s, GPT Realtime 2.1 1.94 s; p90 2.23 s vs 2.46 s. — [Cekura](https://benchmarks.cekura.ai/speech-to-speech/compare/gemini-live-standard-vs-openai-realtime)
- OpenAI realtime pricing: `gpt-realtime-2.1` audio $32 in / $64 out per 1M, text $4 / $24; `gpt-realtime-2.1-mini` audio $10 / $20, text $0.60 / $2.40. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- Gemini Live: `gemini-3.8-live` text $0.75 / $4.50, audio in $3.00 per 1M ($0.005/min), audio out $12 per 1M ($0.018/min); `gemini-3.1-flash-live-preview` same prices. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- Cascaded budgets: ElevenLabs P50 capture/endpointing 120 ms + STT finalization 60 ms + LLM TTFT 250 ms + TTS first audio 110 ms ≈ 680 ms (P95 ~1,560 ms); Twilio (Nov 2025, older) ~1.1 s mouth-to-ear; NVIDIA: <300-500 ms feels immediate, 500-1,000 ms acceptable, >1 s breaks flow. — [ElevenLabs](https://elevenlabs.io/blog/voice-agent-latency-optimization), [Twilio](https://www.twilio.com/en-us/blog/developers/best-practices/guide-core-latency-ai-voice-agents), [NVIDIA](https://perspectives.nvidia.com/nemotron-speech/task/faq/what-end-to-end-latency-should-i-target-for-a-conversational-voice-agent-to-feel/)
- Perceived latency = EOU delay + LLM TTFT + TTS TTFB; LLM TTFT is the biggest variable. — [HF voice-agent latency playbook](https://huggingface.co/blog/dvalle08/voice-agent-latency-playbook)

### Inferences
- Estimated cascade for this app: Flux EOT ~260 ms + Cerebras/Groq TTFT (est. 150-300 ms from EU, unverified) + 30 tokens (~10-60 ms) + streaming TTS first audio ~100 ms ≈ 0.5-0.8 s to earbud; text on the phone ~100 ms earlier than audio. A hint can also appear as text first and audio second.
- A realtime model could be used in text-output mode as an audio-in "listener" (it hears the doctor directly, skipping STT), but you lose the explicit transcript for display/logging unless you also request transcription, and you still need custom NO_HINT logic. Interesting stretch goal, not the hackathon default.

### Gaps
- No benchmark of realtime models in text-output, "decide-to-stay-silent" mode.
- GPT-Realtime-2.1 / Gemini 3.8 Live EU-region availability not verified.

## 5. Consistency of invented facts

### Takeaway
Context is small, so the full transcript plus the briefing plus a short "invented facts" ledger fits easily in every call; confirmed. Keep a structured ledger of every hint the model invents and feed it back, appended after the cached prefix.

### Cited Findings
- All candidate models have large context windows: Haiku 5.5 1M, Gemini 3.5 Flash-Lite 1M, Groq gpt-oss 131k, Cerebras gpt-oss-120b 65k free / 131k paid. — [Haiku 5.5](https://platform.claude.com/docs/en/models/haiku-5-5/overview), [AA Flash-Lite](https://artificialanalysis.ai/models/gemini-3-5-flash-lite), [Groq models](https://console.groq.com/docs/models), [Cerebras models](https://inference-docs.cerebras.ai/models/overview)
- Haiku 5.5 tokenizer counts ~30% more tokens than Haiku 4.5 for the same text. — [Haiku 5.5 overview](https://platform.claude.com/docs/en/models/haiku-5-5/overview)

### Inferences
- Size estimate (own arithmetic): a 10-15 min consultation at ~130-150 words/min ≈ 1,500-2,000 words ≈ 2-3k tokens; briefing ~0.5-1.5k; ledger <300. Total <5k tokens — far below limits, and prefill on fast hosts stays in the tens to low hundreds of ms.
- Pattern: (1) briefing facts (ground truth, cached prefix); (2) "Invented facts so far" list, e.g. `meds: small blue pill every morning, for heart, name unknown`; (3) last N turns or full transcript; (4) instruction: "Never contradict (1) or (2). If the answer is in (1), output NO_HINT. If the patient actor already answered, output NO_HINT."
- Ledger update without extra latency: have the model emit the hint, then after a delimiter a 1-line fact summary (`FACT: meds=...`) that the client strips before TTS; or run a non-blocking second call after the hint is spoken to extract facts.
- Also log what the patient actor actually said (their transcript is the real source of truth) so the model stays consistent with spoken improvisation, not just its own hints.
- Keep the briefing's medical facts conservative (avoid the model inventing drug names/doses that conflict with the case's diagnosis); add a rule "prefer vague lay descriptions over specific drug names unless in the briefing".

### Gaps
- No published study found on consistency failure rates of small models in long role-play with a fact ledger.

## 6. Recommendation: (a) 24-hour hackathon, (b) best quality

### Takeaway
(a) Hackathon: Deepgram (Flux) or Groq Whisper STT + **Groq `openai/gpt-oss-120b` (reasoning low)** or **Cerebras `gpt-oss-120b`** as the hint LLM with a single "NO_HINT or line" call, plus a fast streaming TTS; keep Gemini 3.5 Flash-Lite (thinking minimal) or Claude Haiku 5.5 (effort low) as a drop-in fallback via an OpenAI-compatible client. (b) Best quality: Claude Haiku 5.5 or Gemini 3.5 Flash-Lite for the hint (better role-play/instruction following, still fast), speculative firing on eager end-of-turn, a facts ledger, and EU endpoints; Sonnet 5.5 only if measured TTFT stays acceptable.

### Cited Findings
- Groq gpt-oss-120b $0.15/$0.60 at 500 tok/s, caching supported; gpt-oss-20b $0.075/$0.30 at 1,000 tok/s. — [Groq models](https://console.groq.com/docs/models), [Groq prompt caching](https://console.groq.com/docs/prompt-caching)
- Cerebras gpt-oss-120b fastest on AA provider comparison (1.80 s vs 4.81 s Groq on agentic tasks) and ~1,735 tok/s measured; but free tier is only a $5 one-time credit. — [AA providers](https://artificialanalysis.ai/models/gpt-oss-120b/providers), [Cerebras pricing](https://www.cerebras.ai/pricing)
- Haiku 5.5 $0.10/$0.50, "fastest" Claude, effort low recommended for latency. — [Haiku 5.5](https://platform.claude.com/docs/en/models/haiku-5-5/overview), [Reduce latency](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-latency)
- Gemini 3.5 Flash-Lite default thinking "minimal", $0.30/$2.50, 303 tok/s. — [Gemini thinking](https://aistudio.google.com/docs/thinking), [AA Flash-Lite](https://artificialanalysis.ai/models/gemini-3-5-flash-lite)
- GPT-6 Luna $0.10/$0.50 with effort none and EU data residency. — [gpt-6-luna](https://developers.openai.com/api/docs/models/gpt-6-luna)

### Inferences
- Overall ranking for this hint step: 1) Cerebras gpt-oss-120b; 2) Groq gpt-oss-120b (gpt-oss-20b if speed is everything); 3) Gemini 3.5 Flash-Lite; 4) Claude Haiku 5.5; 5) GPT-6 Luna (effort none, EU residency is a plus); 6) Mistral Small 4. Speech-to-speech (Gemini 3.8 Live, GPT-Realtime-2.1) not recommended as the main path.
- First hour of the hackathon: write a 20-line script that streams 50 calls per candidate from the venue Wi-Fi and records TTFT p50/p95; pick on measured numbers, since no current verified short-prompt TTFT exists publicly.
- Prompt sketch: output exactly `NO_HINT` or one first-person lay sentence ≤20 words; temperature low; max_tokens ~60; stream; show text immediately, send to TTS on first sentence end.

### Gaps
- Final ranking between Cerebras/Groq and Flash-Lite/Haiku for in-character quality is untested; depends on the team's own small eval (10-20 scripted doctor questions with known "covered/not covered" labels).
