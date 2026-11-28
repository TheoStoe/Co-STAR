# Patient persona paintings

Six fictional patient paintings were generated with OpenAI `gpt-image-2` through the imagegen skill's bundled API CLI, at high quality, 1024 × 1536, JPEG. The supplied OpenAI key was read into the process environment for generation only; it is not part of the backend, iOS app, prompts, or repository.

The complete reproducible prompts are in [generation-prompts.jsonl](generation-prompts.jsonl). They use the requested Italian High Renaissance painting treatment: sculptural proportions, soft chiaroscuro, earthy pigments, hand-painted brushwork, aged paint and interconnected craquelure, with contemporary clothing and a neutral full-body standing pose.

Final assets live in `backend/static/personas/`:

- `thomas-58-chest-tightness.jpg` — Thomas Baker, 58
- `s1-chest-pain-ryan.jpg` — Ryan Doyle, 20
- `s2-breathlessness-claudia.jpg` — Claudia Seidl, 37
- `s3-flank-pain-emily.jpg` — Emily Clarke, 19
- `s4-abdominal-pain-daniel.jpg` — Daniel Shaw, 33
- `s5-headache-margaret.jpg` — Margaret Hayes, 63

Clothing and appearance are illustrative design choices where the case does not specify them. These are fictional portraits, not photographs of actual patients.

`GET /v1/cases` exposes all six practice personas. The five additional patients retain the briefings and scoring checklists from `backend/eval/samples/`; see `backend/eval/README.md` for their source attribution and licence information. Their public `portraitPath` resolves against the configured backend origin, so the app uses the same server on a simulator or a physical phone.

The iOS portrait component shows a framed head-and-shoulders crop, with a warm ivory and bronze edge. The original full-body paintings remain intact.

The iOS Overview's **Change Persona** picker remembers the choice on that device. Patient and doctor flows use the selected case; joining a partner still uses the partner's case. Feedback portraits belong to the completed session, and **Practise Again** repeats that session's patient. Images are served as static files; normal app use makes no image-generation API calls.


## Home palette refinement

The active images use the `-home-palette.jpg` variants in `backend/static/personas/`. They were edited with the same OpenAI API CLI and `gpt-image-2`, using each original painting as the edit target and the app's `HandImage.png` as a color-only reference. The [edit prompt](palette-edit-prompt.txt) requests a restrained move from mustard/ochre into pale ivory, stone grey, and dusty blush, while preserving identity, clothing, composition, and painted cracks. The original six full-body paintings listed above are retained beside the new variants.

Versioned image paths make the app request the new paintings instead of reusing cached originals. The shared portrait frame uses a quieter ivory-and-champagne palette to match.
