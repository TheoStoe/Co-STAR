import Foundation
import Observation

/// State of the journey in progress, shared by every screen from the role brief / case intro to the feedback.
@Observable @MainActor
final class PracticeSession {
    let id: SessionID
    let role: Role
    let partner: PartnerKind
    let patientCase: PatientCase
    /// Counts up from 00:00 while a live screen is on screen.
    var elapsedSeconds: Int

    init(id: SessionID = UUID().uuidString, role: Role, partner: PartnerKind, patientCase: PatientCase, elapsedSeconds: Int = 0) {
        self.id = id
        self.role = role
        self.partner = partner
        self.patientCase = patientCase
        self.elapsedSeconds = elapsedSeconds
    }

    var caseLengthSeconds: Int { patientCase.lengthMinutes * 60 }
    var isOverTime: Bool { elapsedSeconds >= caseLengthSeconds }
}
