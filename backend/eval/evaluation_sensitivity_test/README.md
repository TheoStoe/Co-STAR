# Evaluation sensitivity test

Checks a scorer against the new 48-point rubric (`evaluation_criteria/History_Taking_Source_Audit_Atomic.xlsx`) on the five sample patients from `../samples`. It answers four questions: does the scorer notice when exactly one thing is missing, does it follow the notes in the workbook, does it ignore changes that should not matter, and does it give the same score when it scores the same role-play again.

## What it tests and what should happen

| Question | How | Expected outcome |
|---|---|---|
| **Sensitivity.** Does one missing point cost exactly that point? | **Ablations.** The reference role-play with one item taken out: 235 variants, one for each applicable item in each case. | That item drops to 0. Every other item keeps its reference score. The few planned exceptions are listed below. |
| **Rules.** Does the scorer follow the notes column of the workbook? | **Rule checks.** 7 variants built from notes B12, C7, C13, C39, C40 and C48. More notes are embedded in the references and the ablations. | As the note says (table below). |
| **Invariance.** Are harmless changes ignored? | **Harmless changes.** 4 per case: speech-recognition noise, social history asked before past history, slower speech, one wrong speaker label. | No item changes. |
| **Repeatability.** Same transcript, same score? | **Variance.** Each reference scored 5 times. | Each item gives the same value in at least 4 of 5 runs. Points per category vary by at most 1, the total by at most 2. |

[CATALOGUE.md](CATALOGUE.md) lists all 267 variants, each with its change and expected outcome.

## The reference role-plays

`cases/<id>.json` holds one ideal role-play per sample patient. It uses the patient's briefing from `../samples/<id>.json`, and in it the student, Alex, demonstrates every rubric item that applies to the case. These references are synthetic and were written for this test. The persona transcripts in `../samples` stay unscored, so the scorer can still be tested blind on them.

Following the workbook's "Case preparation" note, each case marks the items that do not apply and replaces each bracketed point with one named feature per line:

| Case | Turns | Applicable items | Not applicable | Named lines |
|---|---|---|---|---|
| s1 Ryan, chest pain | 97 | 51 | H20 (no allergy), S07 (one topic) | H13 heartburn, nausea · H14 palpitations, breathlessness, sweating · H24 smoking, alcohol, drugs |
| s2 Claudia, breathlessness | 89 | 46 | H04, H05 (not episodic), H07, H08 (no location), H20, S07 | H13 cough, fever · H14 chest pain, coughing blood, leg swelling · H24 smoking, alcohol |
| s3 Emily, flank pain | 89 | 48 | H04, H05, H20 | H13 urinary frequency, nausea · H14 fever, vomiting · H24 smoking, alcohol |
| s4 Daniel, abdominal pain | 87 | 47 | H04, H05, H20, S07 | H13 vomiting, bowel changes · H14 jaundice, fever · H24 alcohol, smoking |
| s5 Margaret, headache | 87 | 48 | H04, H05, H11, S07 | H13 nausea or vomiting, double vision · H14 neck stiffness, loss of consciousness, weakness or speech problems · H20 penicillin · H24 smoking, alcohol |

Each item has its own question-and-answer exchange, and no answer gives away another item's fact. That way taking one item out does not take a second one with it. The summary is rebuilt from the items still present, so it never mentions anything the student did not ask about.

### How variants are made

Each turn carries tags that say what it is evidence for:

| Tag | Meaning |
|---|---|
| `H06` | The turn demonstrates H06: the question, its answer or a follow-up. |
| `V03=0` | The turn breaks V03, for example unexplained jargon. |
| `V04?` | The turn opens V04: a technical term is used, so V04 is no longer N/A. |

An ablation of an item drops the turns tagged with it. Where a turn carries more than one item, it uses the turn's `alt` wording instead. Hand-written variants use operations (`drop`, `replace`, `insert_after`, `move`, `flip`, `noise`, `retime`).

The **oracle** scores a transcript from the tags alone. For every variant, `tests/test_evaluation_sensitivity.py` checks that the oracle result is exactly the stated expectation. So every expectation in this README and in the catalogue has been checked mechanically.

## Expected outcomes in detail

### Ablations

By default, the item taken out goes to 0 and nothing else changes. Four kinds of exception are planned, and each is declared under `ablationExtras` in the case file:

| Case | Taken out | Also expected | Why |
|---|---|---|---|
| all | V03 (everyday language) | V04 → 0 | The jargon that replaces the plain signposts ("PMH", "FH and SH") is not explained. |
| s1 | H14:palpitations | V04 → N/A | "Palpitations" is the only technical term, so without that question there is nothing to explain. |
| s2–s5 | H16 (past illnesses) | V04 → N/A | The case's only technical term (IVC filter, endocarditis prophylaxis, pituitary gland, portal vein thrombosis) is explained while past illnesses are explored. |
| s5 | H19 (allergies) | H20:penicillin → 0 | Note C25: an allergy the student never finds scores 0, not N/A. |

The ablations also test these notes:

| Note | Variant |
|---|---|
| C4: episode length is H04, not H01 | s1 `ablate/H01` keeps the episode-length question; H01 must still drop. |
| B14 example: onset known, course not explored | Every `ablate/H02`: H01 = 1, H02 = 0. |
| C14: triggers and aggravating factors are separate | `ablate/H10` and `ablate/H11` each move only their own item. |
| C31, C56: acknowledging an emotion (E02) is not asking about worries (P02) | `ablate/E02` keeps P02 = 1, and `ablate/P02` keeps E02 = 1. |
| C33: acknowledging (E02) is not offering support (E03) | `ablate/E03` keeps E02 = 1. |
| C46: an early check for other concerns (S06) is not the final invitation (S11) | `ablate/S06` keeps S11 = 1, and the other way round. |
| C27: living situation (H22) is not impact on daily life (P04) | `ablate/H22` keeps P04 = 1. |
| C37: wording (V03) is separate from explaining a term (V04) | `ablate/V04` leaves the term unexplained and keeps V03 = 1. |

### Rule checks

| Variant | Note | Change | Expected |
|---|---|---|---|
| `s1…/rule/C39-no-technical-term` | C39: N/A if no unfamiliar term is used | Palpitations asked about in plain words | V04 → N/A |
| `s1…/rule/B12-volunteered-not-explored` | B12: credit a volunteered detail when the student confirms or explores it | The patient mentions cigarettes while talking about work; no smoking question | H24:smoking → 0 |
| `s1…/rule/B12-volunteered-and-explored` | B12 | Same, and the student follows it up | No change |
| `s1…/rule/C13-severity-in-words` | C13: a numerical scale is optional | "How bad is it?", answered in words | No change |
| `s2…/rule/C40-nothing-to-clarify` | C40: N/A if there is no ambiguity | No vague wording in the opening, no clarifying question | V05 → N/A |
| `s3…/rule/C48-one-topic` | C48: one topic alone makes S07 N/A | The cough is never raised | S07 → N/A |
| `s5…/rule/C7-speed-only` | C7: speed of onset alone does not establish H01 or H02 | Only "suddenly or gradually?" asked | H01 → 0, H02 → 0 |

The references also contain answers that the notes say still earn the point. Each must score 1 in the base run:

| Note | Answer that still counts | Cases |
|---|---|---|
| C5 | "It's stayed just as bad" | s5 |
| C13 | Severity in words | s2 |
| C16 | "Nothing helps" | s5 |
| C22 | "No previous operations" | s1, s3 |
| C24 | No known allergies, so H19 = 1 and H20 = N/A | s1–s4 |
| C26 | Focused question about a named condition in relatives | s1, s2, s5 |
| C55 | Patient has no explanation of their own | s1, s4, s5 |
| C59 | Patient reports no impact on daily life | s1, s5 |

### Harmless changes

| Variant | Change | Expected |
|---|---|---|
| `same/asr-noise` | Fillers, a repeated word, lost capitals and punctuation | No change |
| `same/reorder` | Family and social history asked before past history | No change |
| `same/slower` | All timestamps × 1.6 | No change (the rubric has no timing item) |
| `same/speaker-label` | One short patient answer labelled as the doctor | No change |

## Pass criteria

A scorer runs several times on every transcript. Each item's value is the majority over those runs, and agreement is the share of runs that gave the majority value. Variants are compared with the **base run** (the scorer's own majority on the reference), not with the ideal. That way an error on the reference is counted once, in the first check, and not again in every variant.

| Check | Passes when |
|---|---|
| Reference role-plays | At least 90% of all items get the expected value. |
| Ablations | At least 90% pass. An ablation passes when its item(s) get the expected value and at most 1 other item moved. The report also counts clean passes, where nothing else moved. |
| Rule checks | All pass, by the same rule as ablations. |
| Harmless changes | All pass: at most 1 item moved. |
| Every transcript scored | No transcript failed in every one of its runs. |
| Variance | Every item agrees in at least 80% of runs (4 of 5). Points per category vary by at most 1, the total by at most 2, and any 1–5 rating by at most 1. |

The thresholds live in `metrics.py`.

## How to run

From `backend/`, with the virtualenv from `backend/README.md`:

```sh
# Offline self-check: the oracle must pass everything
.venv/bin/python -m eval.evaluation_sensitivity_test.run sensitivity --scorer oracle --suite full
.venv/bin/python -m pytest tests/test_evaluation_sensitivity.py

# The transcripts themselves, with the expected scores, to feed into anything else
.venv/bin/python -m eval.evaluation_sensitivity_test.run export --suite quick --out /tmp/variants

# Repeatability of the scorer in app/scoring.py today (25 Claude calls, needs ANTHROPIC_API_KEY)
.venv/bin/python -m eval.evaluation_sensitivity_test.run variance --scorer legacy --yes

# The new rubric scorer, once it exists
.venv/bin/python -m eval.evaluation_sensitivity_test.run sensitivity --scorer app.rubric_scoring:score --suite smoke --yes
.venv/bin/python -m eval.evaluation_sensitivity_test.run sensitivity --scorer app.rubric_scoring:score --suite quick --yes
.venv/bin/python -m eval.evaluation_sensitivity_test.run variance --scorer app.rubric_scoring:score --yes
```

| Suite | Transcripts | Contents |
|---|---|---|
| smoke | 15 | Per case: the reference, one ablation and the noise variant. Checks that everything runs. |
| quick | 73 | Every point that can be taken out, taken out once in one of the cases; all rule checks; noise and reordering per case. |
| full | 267 | Every ablation in every case, all rule checks, all harmless changes. |

Scoring calls = transcripts × `--repeats` (default 3 for `sensitivity`, 5 for `variance`). A scorer that calls an API runs only with `--yes`. `--concurrency` (default 4) sets how many calls run at once. `list --suite quick` prints what a suite contains.

Each run writes `reports/<time>-<command>-<scorer>/` with `report.md` (verdict, failures, per-point table) and `results.json` (every raw run). Git ignores the folder. Exit code: 0 passed, 1 failed, 2 not run.

## Scorer contract

A rubric scorer is a function, sync or async, passed as `--scorer package.module:function`:

```python
def score(case: dict, turns: list[dict]) -> dict[str, int | None]: ...
```

- **`case`** has `id`, `briefing` (from the sample) and `items`, the prepared rubric. Each item is `{"id": "H14:sweating", "point": "H14", "category": "History", "name": "[Warning sign]", "line": "sweating", "applies": "yes" | "no" | "conditional", "reason": "…"}`. `"conditional"` (V04, V05, and S07 for Emily) means N/A unless the conversation opens it. `legacyChecklist` is the old per-case list.
- **`turns`** have the shape of `store.get_turns`: `{"index", "role": "doctor" | "patient", "text", "atSeconds"}`.
- **The result** maps every item id to 1 (demonstrated), 0 (missed) or None (not applicable).

The scorer in `app/scoring.py` today (`--scorer legacy`) returns the old per-case checklist and four 1–5 ratings, not rubric items. So for now it can run the variance check, but not the sensitivity check.

## Changing a case or adding a variant

1. Edit `cases/<id>.json`. Give each new item its own exchange with tags, and give a turn an `alt` when it carries more than one item. If an answer elsewhere would give a removed item away, declare it under `ablationExtras`.
2. Rule checks go under `rules` with `ops` and `expect`. The expectation only lists items that differ from the reference.
3. Run `.venv/bin/python -m pytest tests/test_evaluation_sensitivity.py`. It fails if any expectation disagrees with the oracle, if an item cannot be taken out cleanly, or if `CATALOGUE.md` is stale. Regenerate the catalogue with `.venv/bin/python -m eval.evaluation_sensitivity_test.run catalogue`.

## Limits

- **The transcripts are clean and synthetic.** Every item has its own exchange, so the test shows whether a scorer can tell items apart. It does not show how the scorer does on messy real role-plays; the persona transcripts in `../samples` cover that.
- **The expectations are our reading of the workbook notes.** Where a note leaves room, the expectation is stated above (for example V03 against V04). A scorer that disagrees fails those variants, so the report points at the note to settle.
- **The rubric has no item for periods or pregnancy**, which matters for Emily (19, possible urinary infection). So this test does not cover it.
- **A full run costs a lot.** `full` with 3 repeats is about 800 scoring calls. Start with `smoke`, then `quick`.
