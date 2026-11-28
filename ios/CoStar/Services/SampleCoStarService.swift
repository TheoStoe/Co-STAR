import Foundation

/// Offline `CoStarService` backed by `SampleData` for previews and tests; simulates pairing and live cues with timers.
struct SampleCoStarService: CoStarService {
    var cueInterval: Duration = SampleData.cueInterval
    var pairingDelay: Duration = SampleData.pairingDelay
    var turnInterval: Duration = SampleData.turnInterval

    func overview() async throws -> Overview {
        SampleData.overview
    }

    func sessions() async throws -> [SessionSummary] {
        SampleData.sessions
    }

    func practiceCase() async throws -> PatientCase {
        SampleData.thomas
    }

    func feedback(for sessionID: SessionID) async throws -> Feedback {
        // The design only contains feedback for the Thomas case, so other past sessions have none.
        let otherCaseSessions = SampleData.sessions.filter { $0.patientName != SampleData.thomas.name }.map(\.id)
        guard !otherCaseSessions.contains(sessionID) else { throw CoStarServiceError.notFound }
        return SampleData.feedback(for: sessionID)
    }

    func debriefTopics(for sessionID: SessionID) async throws -> [DebriefTopic] {
        SampleData.debriefTopics
    }

    func createSession(role: Role, partner: PartnerKind, caseID: PatientCase.ID) async throws -> SessionStart {
        let code = role == .patient ? SampleData.pairingCode : nil
        return SessionStart(sessionID: SampleData.latestSessionID, code: code, patientCase: SampleData.thomas)
    }

    func joinSession(code: PairingCode) async throws -> SessionStart {
        guard code == SampleData.pairingCode else { throw CoStarServiceError.notFound }
        return SessionStart(sessionID: SampleData.latestSessionID, code: nil, patientCase: SampleData.thomas)
    }

    func liveTransport(for sessionID: SessionID, role: Role) -> any LiveTransport {
        SampleLiveTransport(role: role, service: self)
    }

    // MARK: Simulation, used by SampleLiveTransport

    func pairingStatus(for code: PairingCode) -> AsyncStream<PairingStatus> {
        let delay = pairingDelay
        return AsyncStream { continuation in
            let task = Task {
                continuation.yield(.waiting)
                try? await Task.sleep(for: delay)
                if !Task.isCancelled {
                    continuation.yield(.joined)
                }
                continuation.finish()
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    func liveCues(for caseID: PatientCase.ID) -> AsyncStream<LiveCue> {
        let cues = caseID == SampleData.thomas.id ? SampleData.thomas.liveCues : []
        let interval = cueInterval
        return AsyncStream { continuation in
            guard !cues.isEmpty else {
                continuation.finish()
                return
            }
            let task = Task {
                var index = 0
                while !Task.isCancelled {
                    continuation.yield(cues[index % cues.count])
                    index += 1
                    try? await Task.sleep(for: interval)
                }
                continuation.finish()
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }
}
