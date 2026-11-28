import Foundation
import Observation

/// State of the journey in progress, shared by every screen from the role brief / case intro to the feedback.
@Observable @MainActor
final class PracticeSession {
    /// Nil until the backend has created or joined the session.
    private(set) var id: SessionID?
    let role: Role
    let partner: PartnerKind
    /// The journey starts on the next case; a joined session's case replaces it.
    private(set) var patientCase: PatientCase
    /// Patient phone: the code to show once the session exists.
    private(set) var pairingCode: PairingCode?
    /// The live link, from pairing until feedback.
    private(set) var live: LiveConnection?
    /// Counts up from 00:00 while a live screen is on screen.
    var elapsedSeconds: Int
    /// Patient: the role brief's AirPods toggle.
    var whispersCues = true {
        didSet { live?.whispersCues = whispersCues }
    }

    init(id: SessionID? = nil, role: Role, partner: PartnerKind, patientCase: PatientCase, elapsedSeconds: Int = 0) {
        self.id = id
        self.role = role
        self.partner = partner
        self.patientCase = patientCase
        self.elapsedSeconds = elapsedSeconds
    }

    var caseLengthSeconds: Int { patientCase.lengthMinutes * 60 }
    var isOverTime: Bool { elapsedSeconds >= caseLengthSeconds }

    /// Patient, or doctor with the AI patient: the backend makes the session. Does nothing once it exists.
    func create(using service: any CoStarService) async throws {
        guard id == nil else { return }
        connect(to: try await service.createSession(role: role, partner: partner, caseID: patientCase.id), using: service)
    }

    /// Doctor with a partner: joins the patient's session by its code.
    func join(code: PairingCode, using service: any CoStarService) async throws {
        guard id == nil else { return }
        connect(to: try await service.joinSession(code: code), using: service)
    }

    func disconnect() {
        live?.close()
    }

    private func connect(to start: SessionStart, using service: any CoStarService) {
        id = start.sessionID
        patientCase = start.patientCase
        pairingCode = start.code
        // The doctor phone of a partner session has no audio at all, so it never asks for the microphone.
        let audio: LiveAudio? = switch (role, partner) {
        case (.patient, _): LiveAudio(mode: .patient)
        case (.doctor, .ai): LiveAudio(mode: .doctorWithAI)
        case (.doctor, .partner): nil
        }
        let live = LiveConnection(role: role, partner: partner,
                                  transport: service.liveTransport(for: start.sessionID, role: role),
                                  audio: audio)
        live.whispersCues = whispersCues
        live.connect()
        self.live = live
    }
}
