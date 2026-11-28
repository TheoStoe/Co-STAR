import SwiftUI

/// Everything the app needs from the backend. `SampleCoStarService` simulates it; a networked implementation can replace it.
protocol CoStarService: Sendable {
    func overview() async throws -> Overview
    func sessions() async throws -> [SessionSummary]
    /// The case to practise next.
    func practiceCase() async throws -> PatientCase
    func feedback(for sessionID: SessionID) async throws -> Feedback
    func debriefTopics(for sessionID: SessionID) async throws -> [DebriefTopic]
    /// Code the patient's phone shows for the doctor to scan or type.
    func pairingCode() async throws -> PairingCode
    /// Emits `.waiting`, then `.joined` once the other phone is connected.
    func pairingStatus(for code: PairingCode) -> AsyncStream<PairingStatus>
    /// Emits the case's live cues in rotation until cancelled.
    func liveCues(for caseID: PatientCase.ID) -> AsyncStream<LiveCue>
}

enum CoStarServiceError: Error, Equatable {
    case notFound
}

extension EnvironmentValues {
    @Entry var coStarService: any CoStarService = SampleCoStarService()
}
