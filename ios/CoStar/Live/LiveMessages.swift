import Foundation

/// Session phases in server order (API.md §2).
enum SessionPhase: String, Sendable, Hashable, Codable, Comparable {
    case waiting
    case live
    case debrief
    case finished

    private var order: Int {
        switch self {
        case .waiting: 0
        case .live: 1
        case .debrief: 2
        case .finished: 3
        }
    }

    static func < (lhs: Self, rhs: Self) -> Bool { lhs.order < rhs.order }
}

enum AudioKind: String, Sendable, Hashable, Codable {
    case cue
    case patientVoice = "patient_voice"
}

/// A JSON text message from the backend (API.md §4). Binary frames are audio and never parsed here.
enum ServerMessage: Sendable, Equatable {
    case state(phase: SessionPhase, peerJoined: Bool, liveSeconds: Int)
    case cue(id: Int, cue: LiveCue, spoken: Bool)
    case audioStart(audioID: Int, kind: AudioKind, sampleRate: Double)
    case audioEnd(audioID: Int)
    case audioClear
    case speaking(active: Bool)
    case topic(id: String, isDone: Bool)
    case error(message: String)

    /// Nil for unknown types or malformed JSON, so a newer backend cannot break the app.
    static func parse(_ text: String) -> ServerMessage? {
        let data = Data(text.utf8)
        let decoder = JSONDecoder()
        guard let type = try? decoder.decode(Envelope.self, from: data).type else { return nil }
        do {
            switch type {
            case "state":
                let m = try decoder.decode(State.self, from: data)
                return .state(phase: m.phase, peerJoined: m.peerJoined, liveSeconds: m.liveSeconds ?? 0)
            case "cue":
                let m = try decoder.decode(Cue.self, from: data)
                return .cue(id: m.id, cue: LiveCue(topic: m.topic, keyword: m.keyword), spoken: m.spoken ?? true)
            case "audio_start":
                let m = try decoder.decode(AudioStart.self, from: data)
                return .audioStart(audioID: m.audioId, kind: m.kind, sampleRate: m.sampleRate ?? 24_000)
            case "audio_end":
                return .audioEnd(audioID: try decoder.decode(AudioEnd.self, from: data).audioId)
            case "audio_clear":
                return .audioClear
            case "speaking":
                return .speaking(active: try decoder.decode(Speaking.self, from: data).active)
            case "topic":
                let m = try decoder.decode(Topic.self, from: data)
                return .topic(id: m.id, isDone: m.isDone)
            case "error":
                return .error(message: (try? decoder.decode(ErrorMessage.self, from: data).message) ?? "")
            default:
                return nil
            }
        } catch {
            return nil
        }
    }

    private struct Envelope: Decodable { let type: String }
    private struct State: Decodable { let phase: SessionPhase; let peerJoined: Bool; let liveSeconds: Int? }
    private struct Cue: Decodable { let id: Int; let topic: String; let keyword: String; let spoken: Bool? }
    private struct AudioStart: Decodable { let audioId: Int; let kind: AudioKind; let sampleRate: Double? }
    private struct AudioEnd: Decodable { let audioId: Int }
    private struct Speaking: Decodable { let active: Bool }
    private struct Topic: Decodable { let id: String; let isDone: Bool }
    private struct ErrorMessage: Decodable { let message: String }
}

/// A JSON text message to the backend (API.md §4).
enum ClientMessage: Sendable, Equatable {
    case startLive
    case endLive
    case endDebrief
    case topic(id: String, isDone: Bool)
    case playbackStarted(audioID: Int)

    /// The message that moves the server to `phase`, if a phone can ask for it.
    init?(requesting phase: SessionPhase) {
        switch phase {
        case .waiting: return nil
        case .live: self = .startLive
        case .debrief: self = .endLive
        case .finished: self = .endDebrief
        }
    }

    var json: String {
        let object: [String: Any] = switch self {
        case .startLive: ["type": "start_live"]
        case .endLive: ["type": "end_live"]
        case .endDebrief: ["type": "end_debrief"]
        case .topic(let id, let isDone): ["type": "topic", "id": id, "isDone": isDone]
        case .playbackStarted(let audioID): ["type": "playback_started", "audioId": audioID]
        }
        let data = (try? JSONSerialization.data(withJSONObject: object, options: .sortedKeys)) ?? Data()
        return String(decoding: data, as: UTF8.self)
    }

    /// Reads a message the app sent; used by the sample transport to simulate the server.
    static func parse(_ text: String) -> ClientMessage? {
        guard let object = try? JSONSerialization.jsonObject(with: Data(text.utf8)) as? [String: Any],
              let type = object["type"] as? String else { return nil }
        switch type {
        case "start_live": return .startLive
        case "end_live": return .endLive
        case "end_debrief": return .endDebrief
        case "topic":
            guard let id = object["id"] as? String, let isDone = object["isDone"] as? Bool else { return nil }
            return .topic(id: id, isDone: isDone)
        case "playback_started":
            guard let audioID = object["audioId"] as? Int else { return nil }
            return .playbackStarted(audioID: audioID)
        default: return nil
        }
    }
}
