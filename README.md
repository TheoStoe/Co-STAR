# Co-Star

Co-Star lets medical students practise history taking in pairs. One student plays the patient, the other the doctor, or the doctor talks to an AI patient. Both phones guide the role-play (case brief, live AirPods cues, a shared debrief) and the app scores the history and communication afterwards.

The iOS app currently runs entirely on sample data. Pairing, the AI patient, live cues, debrief listening and scoring are simulated in the app behind the `CoStarService` protocol so a real backend can be plugged in later.

Design: https://claude.ai/code/artifact/91b66f1a-870a-4b89-9ea7-644411892971 (artboards also in `docs/design/`).

## Repo layout

```
backend/        Placeholder for the future backend (no code yet)
docs/           Design artboards and HIG notes
ios/
  project.yml   XcodeGen spec (source of truth for the Xcode project)
  CoStar/       App: App/, Models/, Services/, DesignSystem/, Features/<Screen>/, Resources/
  CoStarTests/  Swift Testing unit tests
```

## Run

Requires Xcode 27 and [XcodeGen](https://github.com/yonaskolb/XcodeGen).

```sh
cd ios && xcodegen generate
open CoStar.xcodeproj
```

Choose the `CoStar` scheme and an iPhone simulator, then Run (⌘R) or Test (⌘U). Re-run `xcodegen generate` after adding or removing files.
