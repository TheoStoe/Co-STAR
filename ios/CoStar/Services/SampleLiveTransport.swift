import Foundation
import Synchronization

/// Plays the backend's side of the WebSocket offline: the partner joins after a delay, phase requests are
/// answered at once, the patient phone sees the (simulated) doctor phone start, and gets cues while live;
/// the doctor phone gets the sample transcript turn by turn while live.
final class SampleLiveTransport: LiveTransport {
    private struct State {
        var continuation: AsyncStream<TransportEvent>.Continuation?
        var phase: SessionPhase = .waiting
        var peerJoined = false
        var turnsTask: Task<Void, Never>?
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
                // The doctor phone sends start_live itself; the patient phone sees the simulated doctor start shortly after joining.
                guard role == .patient else { return }
                try? await Task.sleep(for: service.pairingDelay)
                update(to: .live)
                var id = 0
                for await cue in service.liveCues(for: SampleData.thomas.id) {
                    id += 1
                    emit(["type": "cue", "id": id, "topic": cue.topic, "keyword": cue.keyword, "spoken": false])
                }
            }
            continuation.onTermination = { [weak self] _ in
                task.cancel()
                self?.state.withLock { $0.turnsTask?.cancel() }
            }
        }
    }

    func send(_ message: ClientMessage) {
        guard let phase = ClientMessage.phaseRequested(by: message) else { return }
        update(to: phase)
    }

    func send(audio: Data) {}

    func close() {
        // Outside the lock: finishing runs onTermination, which takes the lock again.
        let (continuation, turnsTask) = state.withLock { ($0.continuation, $0.turnsTask) }
        turnsTask?.cancel()
        continuation?.finish()
    }

    private func update(to phase: SessionPhase) {
        let changed = state.withLock { state in
            guard phase > state.phase else { return false }
            state.phase = phase
            return true
        }
        if changed { sendState() }
        if changed, phase == .live, role == .doctor { startTurns() }
    }

    /// The doctor phone's live transcript: the sample conversation, one turn per interval, stamped with the real live time.
    private func startTurns() {
        let interval = service.turnInterval
        let task = Task { [weak self] in
            let start = ContinuousClock.now
            for turn in SampleData.thomasTranscript {
                try? await Task.sleep(for: interval)
                guard let self, !Task.isCancelled, self.state.withLock({ $0.phase == .live }) else { return }
                let seconds = Int((ContinuousClock.now - start).components.seconds)
                self.emit(["type": "turn", "id": turn.id, "speaker": turn.speaker.rawValue, "seconds": seconds, "text": turn.text])
            }
        }
        state.withLock {
            $0.turnsTask?.cancel()
            $0.turnsTask = task
        }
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
