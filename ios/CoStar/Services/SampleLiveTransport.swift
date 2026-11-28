import Foundation
import Synchronization

/// Plays the backend's side of the WebSocket offline: the partner joins after a delay, phase requests are
/// answered at once, the doctor phone sees the (simulated) patient phone start, and the patient phone gets cues while live.
final class SampleLiveTransport: LiveTransport {
    private struct State {
        var continuation: AsyncStream<TransportEvent>.Continuation?
        var phase: SessionPhase = .waiting
        var peerJoined = false
    }

    private let role: Role
    private let service: SampleCoStarService
    private let state = Mutex(State())

    init(role: Role, service: SampleCoStarService) {
        self.role = role
        self.service = service
    }

    func events() -> AsyncStream<TransportEvent> {
        AsyncStream { continuation in
            state.withLock { $0.continuation = continuation }
            sendState()
            let task = Task { [role, service] in
                for await status in service.pairingStatus(for: SampleData.pairingCode) where status == .joined {
                    state.withLock { $0.peerJoined = true }
                    sendState()
                }
                guard !Task.isCancelled else { return }
                guard role == .patient else {
                    // The simulated patient phone (the recording phone) starts the role-play shortly after joining.
                    try? await Task.sleep(for: service.pairingDelay)
                    update(to: .live)
                    return
                }
                while state.withLock({ $0.phase }) < .live, !Task.isCancelled {
                    try? await Task.sleep(for: service.pairingDelay)
                }
                var id = 0
                for await cue in service.liveCues(for: SampleData.thomas.id) {
                    id += 1
                    emit(["type": "cue", "id": id, "topic": cue.topic, "keyword": cue.keyword, "spoken": false])
                }
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    func send(_ message: ClientMessage) {
        guard let phase = ClientMessage.phaseRequested(by: message) else { return }
        update(to: phase)
    }

    func send(audio: Data) {}

    func close() {
        state.withLock { $0.continuation?.finish() }
    }

    private func update(to phase: SessionPhase) {
        let changed = state.withLock { state in
            guard phase > state.phase else { return false }
            state.phase = phase
            return true
        }
        if changed { sendState() }
    }

    private func sendState() {
        let (phase, peerJoined) = state.withLock { ($0.phase, $0.peerJoined) }
        emit(["type": "state", "phase": phase.rawValue, "peerJoined": peerJoined, "liveSeconds": 0])
    }

    private func emit(_ object: [String: Any]) {
        guard let data = try? JSONSerialization.data(withJSONObject: object) else { return }
        let text = String(decoding: data, as: UTF8.self)
        _ = state.withLock { $0.continuation?.yield(.text(text)) }
    }
}

extension ClientMessage {
    static func phaseRequested(by message: ClientMessage) -> SessionPhase? {
        switch message {
        case .startLive: .live
        case .endLive: .debrief
        case .endDebrief: .finished
        case .topic, .playbackStarted: nil
        }
    }
}
