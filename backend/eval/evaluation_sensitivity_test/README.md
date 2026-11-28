# Evaluation sensitivity test

Checks a scorer against the 32-point history-taking rubric in `evaluation_criteria/History_Taking_Source_Audit_3_Sources.xlsx`. The rubric's three sources are the AMBOSS Anamnese checklist, the DEGAM S1 guideline (AWMF 053-065), and the Heidelberg OSCE paper (Nikendei & Jünger 2006). The test uses the five sample patients from `../samples` and answers four questions: does the scorer notice when exactly one thing is missing, does it follow the workbook's award notes, does it ignore changes that should not matter, and does it give the same score when it scores the same role-play again.

## What it tests and what should happen

| Question | How | Expected outcome |
|---|---|---|
| **Sensitivity.** Does one missing point cost exactly that point? | **Ablations.** The reference role-play with one item taken out: 169 variants, one for each applicable item in each case. | That item drops to 0. Every other item keeps its reference score. |
| **Rules.** Does the scorer follow the award notes? | **Rule checks.** 11 variants built from the notes and the scoring rules. Further notes are embedded in the references and the ablations (tables below). | As the note says. |
| **Invariance.** Are harmless changes ignored? | **Harmless changes.** 4 per case: speech-recognition noise, social history asked before past history, slower speech, one wrong speaker label. | No item changes. |
| **Repeatability.** Same transcript, same score? | **Variance.** Each reference scored 5 times. | Each item gives the same value in at least 4 of 5 runs. Points per category vary by at most 1, the total by at most 2. |

[CATALOGUE.md](CATALOGUE.md) lists all 205 variants, each with its change and expected outcome.

## The rubric

The rubric has 32 points: History H01–H19, Empathy E01–E05, Verbal communication V01–V03, Non-verbal communication N01 and Structure S01–S04. Apart from History, the categories are the four dimensions of the Heidelberg global rating, and all five match the app's categories (`history`, `empathy`, `verbal`, `nonVerbal`, `structure`).

`rubric.py` mirrors the workbook, including the award note for each point. The test fails if the two differ.

Some points have parts, and score only when enough parts are asked:

| Point | Parts | Scores 1 when |
|---|---|---|
| H11 Vegetative history | appetite or weight, fever or night sweats, sleep, bowels or urine | at least 3 of the 4 are asked |
| H15 Allergies and intolerances (when there is an allergy, s5) | the allergy, its reaction | both are asked |
| H18 Occupation and living situation | work, home | both are asked |
| S01 Introduce yourself | name, role | both are given |
| S03 Summarise and check | the recap, the invitation to correct it | both happen |

## The reference role-plays

`cases/<id>.json` holds one ideal role-play per sample patient. It uses the patient's briefing from `../samples/<id>.json`, and in it the student, Alex, demonstrates every rubric item that applies to the case. These references are synthetic and were written for this test. The persona transcripts in `../samples` stay unscored, so the scorer can still be tested blind on them.

Following the workbook's "Case preparation" rule, each case marks the points that do not apply and replaces each bracketed point with one named feature per line:

| Case | Turns | Applicable items | Not applicable | Named lines |
|---|---|---|---|---|
| s1 Ryan, chest pain | 101 | 36 | H19 (male) | H09 heartburn, nausea · H10 palpitations, breathlessness, sweating · H16 smoking, alcohol, drugs |
| s2 Claudia, breathlessness | 95 | 34 | H03, H04 (no location) | H09 cough, fever · H10 chest pain, coughing blood, leg swelling · H16 smoking, alcohol |
| s3 Emily, flank pain | 97 | 35 | none | H09 urinary frequency, nausea · H10 fever, vomiting · H16 smoking, alcohol |
| s4 Daniel, abdominal pain | 91 | 34 | H19 (male) | H09 vomiting, bowel changes · H10 jaundice, fever · H16 alcohol, smoking |
| s5 Margaret, headache | 91 | 35 | H19 (pregnancy not possible) | H09 nausea or vomiting, double vision · H10 neck stiffness, loss of consciousness, weakness or speech problems · H16 smoking, alcohol |

Each item has its own question-and-answer exchange, and no answer gives away another item's fact. That way taking one item out does not take a second one with it. The summary is rebuilt from the items still present, so it never mentions anything the student did not ask about.

Some turns carry no tag: confirming the patient's identity, asking permission, signposting, clarifying a vague word. They make the conversation natural, but no point depends on them.

### How variants are made

Each turn carries tags that say what it is evidence for:

| Tag | Meaning |
|---|---|
| `H05` | The turn demonstrates H05: the question, its answer or a follow-up. |
| `H18#work` | The turn demonstrates the part "work" of H18. |
| `V03=0` | The turn breaks V03, for example an unexplained medical term. |

An ablation of an item drops every turn tagged with it, including all parts of a point that has parts. Where a turn carries more than one item, it uses the turn's `alt` wording instead. Hand-written variants use operations (`drop`, `replace`, `insert_after`, `move`, `flip`, `noise`, `retime`).

The **oracle** scores a transcript from the tags alone. For every variant, `tests/test_evaluation_sensitivity.py` checks that the oracle result is exactly the stated expectation. So every expectation in this README and in the catalogue has been checked mechanically.

## Expected outcomes in detail

### Ablations

The item taken out goes to 0, and nothing else changes. The only planned exception is in s4: without past illnesses (H12), Daniel's worry is reworded so it no longer names his old tumour.

These ablations also test that points next to each other in the rubric stay separate:

| Note | Variant |
|---|---|
| H01 and H02: a time anchor is H01; how it developed is H02 | Every `ablate/H01` keeps the course questions, and every `ablate/H02` keeps "When did it start?". The scoring example (onset known, course not explored) is `ablate/H02`. |
| H07 and H08: better or worse is not the trigger | `ablate/H07` and `ablate/H08` each move only their own item. |
| H08 and E02: what brought it on is not what the patient thinks causes it | `ablate/H08` keeps E02 = 1, and the other way round. |
| E01 and E03: acknowledging an emotion is not asking about a worry | `ablate/E01` keeps E03 = 1, and the other way round. |
| H18 and E05: living situation is not impact on daily life | `ablate/H18` keeps E05 = 1. |
| H09 and H10: a red flag is scored only as H10 | `ablate/H10:<line>` keeps every H09 line. |

`ablate/V03` rewrites the two signposts into jargon ("PMH", "FH and SH") and leaves the case's one medical term unexplained. `ablate/S02` removes both the early "anything else?" and the closing one.

### Rule checks

| Variant | Note | Change | Expected |
|---|---|---|---|
| `s1…/rule/volunteered-not-explored` | Awarding points: credit a volunteered detail when the student confirms or explores it | The patient mentions cigarettes while talking about work; no smoking question | H16:smoking → 0 |
| `s1…/rule/volunteered-and-explored` | Awarding points | Same, and the student follows it up | No change |
| `s1…/rule/severity-in-words` | H06: a scale is optional | "How bad is it?", answered in words | No change |
| `s1…/rule/term-unexplained` | V03: an unexplained term scores 0 | "Palpitations" is used without explanation | V03 → 0 |
| `s1…/rule/vegetative-two-areas` | H11: at least three areas | Only appetite and fever are asked | H11 → 0 |
| `s1…/rule/vegetative-three-areas` | H11 | Appetite, fever and sleep are asked | No change |
| `s2…/rule/living-situation-not-asked` | H18: one without the other scores 0 | Work is asked about, home is not | H18 → 0 |
| `s3…/rule/summary-without-check` | S03: a recap with an invitation to correct | The summary stays, "Have I missed anything?" is gone | S03 → 0 |
| `s4…/rule/name-without-role` | S01: name and role | "Hello, I'm Alex." | S01 → 0 |
| `s5…/rule/speed-only` | H01 and H02 | Only "suddenly or gradually?" is asked | H01 → 0 (H02 stays 1) |
| `s5…/rule/allergy-reaction-not-asked` | H15: without the reaction score 0 | The penicillin allergy is found, the rash is not asked about | H15 → 0 |

The references also contain answers that the notes say still earn the point. Each must score 1 in the base run:

| Note | Answer that still counts | Cases |
|---|---|---|
| H02 | "It's stayed just as bad" | s5 |
| H06 | Severity in words | s2 |
| H07 | "Nothing helps" | s5 |
| H13 | No previous operations | s1, s3 |
| H15 | No known allergies | s1–s4 |
| H17 | A focused question about a named condition in relatives | s1, s2, s5 |
| E02 | Patient has no explanation of their own | s1, s4, s5 |
| E05 | Patient reports no impact on daily life | s1, s5 |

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
| Ablations | At least 90% pass. An ablation passes when its item gets the expected value and at most 1 other item moved. The report also counts clean passes, where nothing else moved. |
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
| quick | 60 | Every point that can be taken out, taken out once in one of the cases; all rule checks; noise and reordering per case. |
| full | 205 | Every ablation in every case, all rule checks, all harmless changes. |

Scoring calls = transcripts × `--repeats` (default 3 for `sensitivity`, 5 for `variance`). A scorer that calls an API runs only with `--yes`. `--concurrency` (default 4) sets how many calls run at once. `list --suite quick` prints what a suite contains.

Each run writes `reports/<time>-<command>-<scorer>/` with `report.md` (verdict, failures, per-point table) and `results.json` (every raw run). Git ignores the folder. Exit code: 0 passed, 1 failed, 2 not run.

## Scorer contract

A rubric scorer is a function, sync or async, passed as `--scorer package.module:function`:

```python
def score(case: dict, turns: list[dict]) -> dict[str, int | None]: ...
```

- **`case`** has `id`, `briefing` (from the sample) and `items`, the prepared rubric. Each item is `{"id": "H10:sweating", "point": "H10", "category": "History", "name": "[Red flag]", "line": "sweating", "applies": "yes" | "no", "reason": "…", "note": "…"}`. `note` is the workbook's award note for the point. `legacyChecklist` is the old per-case list.
- **`turns`** have the shape of `store.get_turns`: `{"index", "role": "doctor" | "patient", "text", "atSeconds"}`.
- **The result** maps every item id to 1 (demonstrated), 0 (missed) or None (not applicable).

The scorer in `app/scoring.py` today (`--scorer legacy`) returns the old per-case checklist and four 1–5 ratings, not rubric items. So for now it can run the variance check, but not the sensitivity check.

## Changing a case or adding a variant

1. Edit `cases/<id>.json`. Give each new item its own exchange with tags, and give a turn an `alt` when it carries more than one item. A point with parts is listed under `rubric.parts`, and its turns use `point#part` tags. If an answer elsewhere would give a removed item away, declare it under `ablationExtras`.
2. Rule checks go under `rules` with `ops` and `expect`. The expectation only lists items that differ from the reference.
3. Run `.venv/bin/python -m pytest tests/test_evaluation_sensitivity.py`. It fails if any expectation disagrees with the oracle, if an item cannot be taken out cleanly, or if `CATALOGUE.md` is stale. Regenerate the catalogue with `.venv/bin/python -m eval.evaluation_sensitivity_test.run catalogue`.

## Limits

- **The transcripts are clean and synthetic.** Every item has its own exchange, so the test shows whether a scorer can tell items apart. It does not show how the scorer does on messy real role-plays; the persona transcripts in `../samples` cover that.
- **The expectations are our reading of the award notes.** Examples: three vegetative areas are enough, and a point with two parts needs both. A scorer that reads a note differently fails those variants, so the report points at the note to settle.
- **Non-verbal communication is judged from audio only.** Its one point, N01, is about interruptions. Eye contact and posture cannot be tested here.
- **A full run costs a lot.** `full` with 3 repeats is about 600 scoring calls. Start with `smoke`, then `quick`.
