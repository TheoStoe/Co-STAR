# Co-Star

Co-Star lets medical students practise history taking in pairs. One student plays the patient, the other the doctor, or the doctor talks to an AI patient. Both phones guide the role-play (case brief, live AirPods cues, a shared debrief) and the app scores the history and communication afterwards.

The iOS app talks to the backend in `backend/` (contract: `backend/API.md`) through `RemoteCoStarService`. `SampleCoStarService` simulates the backend for SwiftUI previews and unit tests.

Design: https://claude.ai/code/artifact/91b66f1a-870a-4b89-9ea7-644411892971 (artboards also in `docs/design/`).

## Repo layout

```
backend/        Python API: pairing, live voice, debrief and scoring
docs/           Design artboards and HIG notes
webpage/        Co-Star landing page (React, TypeScript, Vite); see webpage/README.md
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

Start the backend first (`backend/.venv/bin/python -m app`, see `backend/README.md`); it listens on port 8100.
Choose the `CoStar` scheme and an iPhone simulator, then Run (⌘R) or Test (⌘U). The app connects to `https://co-star.tech` by default. To use your local backend, set the launch argument `-backendURL http://localhost:8100`. Re-run `xcodegen generate` after adding or removing files.

On a real iPhone, point the app at your Mac's address on the same Wi-Fi with the launch argument `-backendURL http://192.168.x.y:8100` (Edit Scheme › Run › Arguments). A pairing session needs two phones; the AI patient needs one.

Deployment and server operations: [deploy/README.md](deploy/README.md). The webpage is live at https://co-star.tech; the API uses the same HTTPS origin.

On first launch, enter the shared testing password. It is verified by the backend and stored securely in the device Keychain for subsequent launches. Server configuration is documented in `deploy/README.md`; do not commit credentials.
