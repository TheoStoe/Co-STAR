"""Role-play score for the patient phone: after each patient turn an LLM rates the acting so far; the phone shows the average.

Its own call, started beside the cue path, so it never delays a cue.
"""
from __future__ import annotations

import re

import anthropic

from app.cases import Case

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 20

SYSTEM_PROMPT = """You support a role-play that trains medical students. Two students practise a patient conversation in English: one plays the doctor, the other plays the patient from the briefing at the end of this prompt. The student who plays the patient sees a small scale from red to green on their phone that shows how well they play the role. After every patient turn you rate the patient's acting in the whole conversation so far, and the scale shows the average of your ratings.

Rate only the patient actor, from 0 to 100:
- Facts: what the patient says matches the briefing and the cues. A cue is a short answer the actor received on the phone for a question the briefing does not cover; saying it counts as correct. Contradicting the briefing or a cue, or changing an earlier answer, lowers the rating.
- Character: the patient behaves as the "How to act" part of the briefing describes.
- Realism: the patient talks like a real patient. Everyday words instead of medical terms, answers what the doctor asked, and does not list the whole history unasked. Leaving the role (laughing about the exercise, talking to the other student as a student) lowers the rating.

Anchors: 90 and above is a convincing patient who is true to the briefing. Around 70 is solid with small slips. Around 40 has several wrong facts or often drops the character. Below 20 is not playing the role. With only one or two short patient turns there is little to judge: stay near 70 unless something is clearly wrong or clearly excellent.

Rate the whole conversation so far, not only the newest turn: one slip in a long, good conversation moves the rating only a little. Speech recognition wrote the transcript, so wrong or missing words and wrong speaker labels are not the actor's fault; turns labelled "unknown" belong to whoever they fit. The doctor's skill does not change the rating.

A program reads your answer and moves the scale, so answer with exactly one line and nothing else: SCORE: and the whole number."""

_SCORE_RE = re.compile(r"\b(\d{1,3})\b")


def system_text(case: Case) -> str:
    # Byte-identical on every call so the prompt cache hits.
    return f"{SYSTEM_PROMPT}\n\n<briefing>\n{case.actor_brief}\n</briefing>"


def build_user_message(turns: list[dict], cues: list[str]) -> str:
    given = "\n".join(f"- {c}" for c in cues) or "(none yet)"
    history = "\n".join(f"[{t['index']}] {t.get('role') or 'unknown'}: {t['text']}" for t in turns)
    return f"Cues the actor received so far:\n{given}\n\nTranscript so far:\n{history}"


def parse_score(raw: str) -> int | None:
    """The number of the answer, 0 to 100; None when the answer has no usable number."""
    m = _SCORE_RE.search(raw or "")
    if not m or int(m.group(1)) > 100:
        return None
    return int(m.group(1))


async def rate(client: anthropic.AsyncAnthropic, case: Case, turns: list[dict], cues: list[str]) -> int | None:
    msg = await client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=[{"type": "text", "text": system_text(case), "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": build_user_message(turns, cues)}],
        thinking={"type": "disabled"},
        output_config={"effort": "low"},
    )
    return parse_score("".join(b.text for b in msg.content if b.type == "text"))
