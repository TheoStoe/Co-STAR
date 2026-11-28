"""Cue LLM for questions outside the catalog: labels each new turn (doctor/patient) and writes a short patient cue when needed."""
from __future__ import annotations

import re
from dataclasses import dataclass

import anthropic

from app.cases import Case

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 120
MAX_HINT_WORDS = 9  # longer than this is leaked reasoning, not a patient line
CEREBRAS_URL = "https://api.cerebras.ai/v1"  # OpenAI-compatible, so the openai SDK is the client
CEREBRAS_MODEL = "qwen-3.8-27b"

SYSTEM_PROMPT = """You support a role-play that trains medical students. Two students practise a patient conversation in English in one room: one plays the doctor, the other plays the patient from the briefing at the end of this prompt. One microphone hears both, and speech recognition cuts the audio into turns without saying who spoke. You are called once per new turn, and your answer does two jobs.

First, label the newest turn as doctor or patient. The conversation starts with the doctor's greeting. Doctors greet, ask, explain and give instructions; patients describe symptoms, answer and talk about their life and feelings. Turns usually alternate, but one person can have two turns in a row when the microphone split a sentence or the doctor adds a second question. "unknown" marks a turn not labelled yet, and earlier labels can be wrong, so judge the newest turn mainly by what it says. A turn that states an invented fact, or answers the question the doctor just asked, is the patient speaking: after a hint the actor says it aloud.

Second, decide whether the patient actor needs a hint. When the doctor asks something the briefing does not answer, the actor would have to improvise and might break the case. Instead you write a cue: a few key words that the actor turns into their own sentence. The cue appears on screen and is read into the actor's earbud while the doctor waits, so every word costs time.

Give a hint when the newest turn is from the doctor and asks for information about the patient (indirect forms like "Tell me about your family" or "Can you describe the pain?" count). If the briefing answers the question, the cue is the key words from the briefing, and CHECK says "in briefing": that cue is only shown on screen, as a reminder. If the briefing does not answer it, you invent a fitting fact, and CHECK says "not in briefing": that cue is also spoken. If an invented fact already answers it, the actor has probably forgotten it: repeat the cue of that fact (the words after the topic label), never changed. Write NO_HINT for greetings, small talk, explanations, instructions, announcements, and every patient turn. A turn can contain several voices when nobody paused: if a doctor question in it is already answered later in the same turn, write NO_HINT. The microphone also splits one question into two turns: a newest turn that only adds words to the doctor's previous question, without asking anything new, gets NO_HINT.

The hint is a cue, not a sentence:
- Two to five key words that carry the fact, in plain everyday words. No "I", no filler, no full sentence.
- Numbers as digits, not words: "4-5 times", "7/10", "20 a day", "3 days".
- Starts with the fact: no "Well,", no "Hint:", no quotation marks.
- Consistent with the briefing and every invented fact, medically plausible for this case.
- Vague lay descriptions rather than exact drug names or doses.
- Answers only what was asked; no new symptoms.

Answer with exactly three plain lines. Line 1: ROLE: doctor or ROLE: patient. Line 2: CHECK: what the turn asks for in two to four words, then one of "in briefing", "not in briefing", "invented fact" or "no question". Line 3: NO_HINT or the cue. A speech synthesizer reads line 3 aloud into the actor's ear exactly as you write it, so your answer holds only these three lines and no other explanation.

Examples. They come from a different case (Anna, 34, headaches) and only show the decisions and the format; never reuse their facts.

1. "Good morning, I'm Doctor Patel. May I ask you a few questions?"
ROLE: doctor
CHECK: greeting, no question
NO_HINT

2. "Where exactly is the headache?" (in her briefing)
ROLE: doctor
CHECK: pain location, in briefing
Behind the eyes, throbbing

3. "Mostly behind my eyes. It throbs."
ROLE: patient
CHECK: patient answer, no question
NO_HINT

4. "Do you take any medicines?" (not in her briefing, no invented fact)
ROLE: doctor
CHECK: current medicines, not in briefing
Paracetamol, only when bad

5. "Any allergies?" (not in her briefing)
ROLE: doctor
CHECK: allergies, not in briefing
None known

6. "Sorry, what did you take for it?" (invented fact: "medication: Paracetamol, only when bad")
ROLE: doctor
CHECK: current medicines, invented fact
Paracetamol, only when bad

7. "your parents, anything similar?" (previous turn, doctor: "And what about your family,")
ROLE: doctor
CHECK: family history, not in briefing
Mum, migraines too

8. "Alright. I'll check your eyes now."
ROLE: doctor
CHECK: announcement, no question
NO_HINT

The briefing and the invented facts are the only truth about the patient."""

ROLES = ("doctor", "patient")


def system_text(case: Case) -> str:
    # Byte-identical on every call so the prompt cache hits.
    return f"{SYSTEM_PROMPT}\n\n<briefing>\n{case.actor_brief}\n</briefing>"


@dataclass
class HintResult:
    role: str                 # "doctor" or "patient"
    hint: str | None          # None means NO_HINT
    in_briefing: bool         # True: the role brief answers it (screen only)
    topic: str                # card label from the CHECK line, e.g. "Current medicines"
    raw: str                  # raw model text
    input_tokens: int         # usage.input_tokens (uncached part only, as the API reports it)
    cache_read_tokens: int


def fallback_role(turns: list[dict]) -> str:
    """Role by alternation: opposite of the last labelled earlier turn, doctor for turn 0."""
    earlier = turns[:-1]
    for t in reversed(earlier):
        if t.get("role") in ROLES:
            return "patient" if t["role"] == "doctor" else "doctor"
    return "doctor" if len(earlier) % 2 == 0 else "patient"


_ROLE_RE = re.compile(r"^\W*(?:role\W*)?(doctor|patient)\b\W*(.*)$", re.IGNORECASE)
_NO_HINT_RE = re.compile(r"^\W*no[\s_-]*hint\W*$", re.IGNORECASE)
_LABEL_RE = re.compile(r"^(?:hint|line\s*2|patient|answer)\s*:\s*", re.IGNORECASE)
_CHECK_RE = re.compile(r"^\W*check\W*", re.IGNORECASE)
_CHECK_TAIL_RE = re.compile(r",?\s*(not in briefing|in briefing|invented fact|no question)\W*$", re.IGNORECASE)
_QUOTES = "\"'`“”‘’«»"


def _clean_hint(line: str) -> str | None:
    s = line.strip().lstrip("-*• ").strip()
    s = _LABEL_RE.sub("", s).strip()
    s = s.strip(_QUOTES).strip()
    if not s or _NO_HINT_RE.match(s):
        return None
    return s


def parse_output(raw: str, fallback: str) -> tuple[str, str | None]:
    """Parse the answer. Never raises; unknown format gives (fallback, None)."""
    lines = [ln.strip() for ln in (raw or "").splitlines() if ln.strip()]
    role, rest, start = fallback, "", 0
    for i, ln in enumerate(lines[:3]):
        m = _ROLE_RE.match(ln)
        if m:
            role, rest, start = m.group(1).lower(), m.group(2), i + 1
            break
    else:
        return fallback, None  # no role line at all: do not trust anything else
    # Hint is the LAST line: the model sometimes writes its reasoning first and the real hint at the end.
    candidate = lines[-1] if start < len(lines) else rest
    is_meta = bool(_ROLE_RE.match(candidate) or re.match(r"\W*check\b", candidate, re.I))  # seen live: answer ended after the CHECK line
    hint = _clean_hint(candidate) if candidate and not is_meta else None
    if hint and len(hint.split()) > MAX_HINT_WORDS:
        hint = None  # reasoning text must never reach the earbud
    if role != "doctor":
        hint = None  # hints only answer doctor turns
    return role, hint


def _check_line(raw: str) -> str:
    return next((ln for ln in (raw or "").splitlines() if re.match(r"\W*check\b", ln, re.I)), "")


def is_in_briefing(raw: str) -> bool:
    """True when the CHECK line says the briefing answers the question."""
    check = _check_line(raw).lower()
    return "in briefing" in check and "not in briefing" not in check


def check_topic(raw: str) -> str:
    """Card label from "CHECK: current medicines, not in briefing" -> "Current medicines"."""
    s = _CHECK_TAIL_RE.sub("", _CHECK_RE.sub("", _check_line(raw))).strip(" ,.:;" + _QUOTES)
    s = " ".join(s.split()[:3])
    return s[:1].upper() + s[1:] if s else "Answer"


def build_user_message(turns: list[dict], invented_facts: list[str]) -> str:
    facts = "\n".join(f"- {f}" for f in invented_facts) or "(none yet)"
    history = "\n".join(
        f"[{t['index']}] {t.get('role') or 'unknown'}: {t['text']}" for t in turns[:-1]
    ) or "(nothing yet, this is the first turn)"
    new = turns[-1]
    return (
        f"Invented facts so far (prepared answers and earlier cues, as topic: cue):\n{facts}\n\n"
        f"Transcript so far:\n{history}\n\n"
        f"Newest turn, label it and decide on a hint:\n[{new['index']}] {new['text']}"
    )


def _result(raw: str, turns: list[dict], input_tokens=0, cache_read_tokens=0, refused=False) -> HintResult:
    role, hint = parse_output(raw, fallback_role(turns))
    return HintResult(role=role, hint=None if refused else hint, in_briefing=is_in_briefing(raw), topic=check_topic(raw),
                      raw=raw, input_tokens=input_tokens, cache_read_tokens=cache_read_tokens)


async def get_hint(client: anthropic.AsyncAnthropic, case: Case, turns: list[dict], invented_facts: list[str],
                   on_first_token=None) -> HintResult:
    first = True
    async with client.messages.stream(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=[{"type": "text", "text": system_text(case), "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": build_user_message(turns, invented_facts)}],
        thinking={"type": "disabled"},  # hidden thinking delayed hint turns by about 1 s; the CHECK line does the reasoning
        output_config={"effort": "low"},
    ) as stream:
        async for text in stream.text_stream:
            if first and text:
                first = False
                if on_first_token:
                    on_first_token()
        msg = await stream.get_final_message()
    raw = "".join(b.text for b in msg.content if b.type == "text")
    return _result(raw, turns, msg.usage.input_tokens or 0, msg.usage.cache_read_input_tokens or 0,
                   refused=msg.stop_reason == "refusal")


async def get_hint_cerebras(client, case: Case, turns: list[dict], invented_facts: list[str], on_first_token=None) -> HintResult:
    """Same prompt and answer format on Cerebras (measured in the prototype: about 300 ms total against about 900 ms for Haiku)."""
    stream = await client.chat.completions.create(
        model=CEREBRAS_MODEL, stream=True, max_completion_tokens=MAX_TOKENS,
        reasoning_effort="none",  # reasoning is on by default and would cost seconds
        messages=[{"role": "system", "content": system_text(case)},
                  {"role": "user", "content": build_user_message(turns, invented_facts)}],
    )
    raw, first = "", True
    async for chunk in stream:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            if first and on_first_token:
                on_first_token()
            first = False
            raw += delta
    return _result(raw, turns)
