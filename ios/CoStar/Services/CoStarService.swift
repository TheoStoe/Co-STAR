import SwiftUI

/// Everything the app needs from the backend (backend/API.md). `RemoteCoStarService` talks to it; `SampleCoStarService` simulates it for previews and tests.
protocol CoStarService: Sendable {
    func overview() async throws -> Overview
    func sessions() async throws -> [SessionSummary]
    /// The case to practise next.
    func practiceCase() async throws -> PatientCase
    func practiceCases() async throws -> [PatientCase]
    /// `path` is a case's or session's `portraitPath`.
    func portraitURL(path: String?) -> URL?
    /// Throws `.timedOut` if scoring takes too long.
    func feedback(for sessionID: SessionID) async throws -> Feedback
    func debriefTopics(for sessionID: SessionID) async throws -> [DebriefTopic]
    /// Patient (partner session with a code) or doctor with the AI patient.
    func createSession(role: Role, partner: PartnerKind, caseID: PatientCase.ID) async throws -> SessionStart
    /// Doctor with a partner. Throws `.notFound` for a wrong code, `.conflict` if another doctor joined.
    func joinSession(code: PairingCode) async throws -> SessionStart
    /// The session's socket; not connected until `events()` is iterated.
    func liveTransport(for sessionID: SessionID, role: Role) -> any LiveTransport
}

/// A session the backend created or joined: its id, the code to show (patient only) and its case.
struct SessionStart: Sendable, Hashable, Decodable {
    let sessionID: SessionID
    let code: PairingCode?
    let patientCase: PatientCase

    init(sessionID: SessionID, code: PairingCode?, patientCase: PatientCase) {
        self.sessionID = sessionID
        self.code = code
        self.patientCase = patientCase
    }

    private enum CodingKeys: String, CodingKey {
        case sessionID = "sessionId"
        case code
        case patientCase = "case"
    }

    init(from decoder: any Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        sessionID = try container.decode(SessionID.self, forKey: .sessionID)
        code = try container.decodeIfPresent(String.self, forKey: .code).map(PairingCode.init(digits:))
        patientCase = try container.decode(PatientCase.self, forKey: .patientCase)
    }
}

enum CoStarServiceError: Error, Equatable {
    case notFound
    /// 409 with the backend's reason, e.g. another doctor phone already joined the code.
    case conflict(String)
    case badStatus(Int)
    /// Feedback was still being scored when the app gave up waiting.
    case timedOut
}

extension EnvironmentValues {
    @Entry var coStarService: any CoStarService = SampleCoStarService()
}

extension CoStarService {
    func practiceCases() async throws -> [PatientCase] {
        [try await practiceCase()]
    }

    func portraitURL(path: String?) -> URL? { nil }
}
