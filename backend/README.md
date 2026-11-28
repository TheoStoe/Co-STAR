# Co-Star backend

No code yet. The iOS app simulates everything below in `SampleCoStarService`; a real backend will be plugged in behind the Swift protocol `CoStarService` (`ios/CoStar/Services/CoStarService.swift`).

## Planned jobs

- **Pairing**: create a session, show it as a QR code and 6-digit code on the patient's phone, let the doctor's phone join by scanning or typing the code, and report when both are connected.
- **AI patient**: play the case patient by voice when the doctor practises alone.
- **Live cues**: whisper short answer keywords to the patient student via AirPods during the role-play.
- **Debrief listening**: listen to the shared debrief and tick off the talking points as they are covered.
- **Scoring**: score the history against the AMBOSS history checklist and communication against the OSCE global rating (Heidelberg), and produce the feedback summary.
