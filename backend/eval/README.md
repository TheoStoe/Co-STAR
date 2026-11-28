# Evaluation samples

Five made-up history-taking role-plays for testing the scorer. Each file in `samples/` holds one case (the patient), one student persona (the doctor) and the role-play transcript. None of them has been scored yet.

| File | Patient | Source | Student | Patient played by | Length |
|---|---|---|---|---|---|
| `s1-chest-pain-ryan` | Ryan Doyle, 20, burning chest pain | MTSamples row 4809 | Tim, 3rd year: confident, leading questions | AI | 3:42 |
| `s2-breathlessness-claudia` | Claudia Seidl, 37, increasing breathlessness | MTSamples row 3203 | Lena, 2nd year: nervous, question list | classmate | 5:27 |
| `s3-flank-pain-emily` | Emily Clarke, 19, dysuria and left flank pain | MTSamples row 3341 | Aylin, final year: empathic, slow | AI | 8:22 |
| `s4-abdominal-pain-daniel` | Daniel Shaw, 33, upper abdominal pain into the back | PMC-Patients 4748507-1 | Mateo, 4th year exchange student: English B2 | classmate | 5:27 |
| `s5-headache-margaret` | Margaret Hayes, 63, sudden headache, drooping eyelid | PMC-Patients 4753334-1 | Jonas, 5th year: fast, jargon, interrupts | AI | 3:44 |

No student covers everything. The gaps come from each persona's style; they are not listed anywhere, so the scorer can be tested blind.

## File format

```
id, title, language
source    dataset, url, row | patientUid/pmid/pmcid, license,
          kept[] (facts from the source), adapted[] (changed for the setting), added[] (made up, consistent)
case      name, age, sex, setting, chiefComplaint, openingLine,
          briefing (the full patient story, same style as BRIEFING in app/cases/thomas.py),
          checklist[] (history items, same role as CHECKLIST in thomas.py)
student   name, year, partner ("ai" | "partner"), persona, traits[]
session   partner, lengthSeconds, timing
transcript[{id, speaker: "doctor"|"patient", seconds, text}]   (same shape as Feedback.transcript in API.md)
```

Timestamps are synthetic: each persona has its own speaking rate and pause lengths. A patient turn that ends in "—" was interrupted by the doctor.

## Running the scorer on a sample

`score_roleplay` reads `case.briefing`, `case.checklist` and stored turns (`role`, `text`, `atSeconds`). Not run yet:

```python
import asyncio, json
from types import SimpleNamespace
from app.scoring import score_roleplay

s = json.load(open("eval/samples/s1-chest-pain-ryan.json"))
case = SimpleNamespace(briefing=s["case"]["briefing"], checklist=s["case"]["checklist"])
turns = [{"role": t["speaker"], "text": t["text"], "atSeconds": t["seconds"]} for t in s["transcript"]]
print(asyncio.run(score_roleplay(case, turns)))
```

## How the samples were made

1. **Pick a source case.** Adult patient, one clear main complaint, a source history with complaint, past history, medication and ideally social history. PMC-Patients rows were also limited to the commercial-use Open Access subset (`file_path` starts with `oa_comm`).
2. **Map the facts onto the history-taking sections** (opening, presenting complaint, past history, medication, allergies, systems review, gynaecological history, alcohol, smoking and drugs, family and social history, closing). Each section is filled with facts from the source. Gaps get plausible details that fit the diagnosis, and every such detail is listed under `source.added`.
3. **Write the patient briefing** with an opening line, what is revealed only when asked, and a personality.
4. **Define the student persona**: year, style, typical habits.
5. **Write the role-play.** The doctor follows the persona. The patient reveals only what the doctor asks about.

These five were written by hand (Claude). To make more, steps 4 and 5 can be two LLM agents talking to each other: a student agent with the persona and an AI patient with the briefing (the same rules as `app/voice/ai_patient.py`).

The German FSP practice case (`background/atemnot-lungenembolie.pdf`) and the AMBOSS Anamnese page supplied only the section order. No text from either was copied.

## Licences and attribution

- **MTSamples** (`harishnair04/mtsamples`): the Hugging Face card says `apache-2.0`, but the uploader set that tag. mtsamples.com itself grants no licence and calls the samples "for reference purpose only". Use the rows only as inspiration: the samples here keep a handful of facts and are entirely rewritten. Do not ship MTSamples text.
- **PMC-Patients** (`zhengyun21/PMC-Patients`): `CC BY-NC-SA 4.0`. Use is non-commercial only, with attribution, and adaptations of the dataset must use the same licence. Each underlying article carries its own licence. Both articles used here are in `oa_comm` and are CC BY. For a commercial product, take cases from the original CC BY articles, not from the dataset.
  - Zhao Z, Jin Q, Chen F, Peng T, Yu S. A large-scale dataset of patient summaries for retrieval-based clinical decision support systems. *Scientific Data* 2023.
  - s4: *Successful Plasma Exchange for Acute Pancreatitis Complicated With Hypertriglyceridemia*. J Investig Med High Impact Case Rep 2015. PMID 26904702, PMC4748507, CC BY.
  - s5: *Isolated Cranial Nerve-III Palsy Secondary to Perimesencephalic Subarachnoid Hemorrhage*. Case Rep Neurol Med 2016. PMID 26949557, PMC4753334, CC BY.
