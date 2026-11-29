import Foundation
import Observation

/// The live link of one practice session, from pairing until feedback: server state for the views, sends, and audio routing.
@Observable @MainActor
final class LiveConnection {
    let role: Role
    let partner: PartnerKind

    private(set) var phase: SessionPhase = .waiting
    private(set) var peerJoined = false
    /// Seconds since `start_live` according to the server, for a phone that reconnects.
    private(set) var liveSeconds = 0
    /// False until the first state message and while reconnecting.
    private(set) var isConnected = false
    private(set) var cue: LiveCue?
    /// Patient phone: the role-play score from the server, 0 to 100; nil until the first patient turn was rated.
    private(set) var roleScore: Int?
    private(set) var isAISpeaking = false
    /// Doctor phone: the role-play so far, ordered by turn id.
    private(set) var transcript: [TranscriptTurn] = []
    /// Latest done state per debrief topic id, from either phone or the listener.
    private(set) var topicStates: [String: Bool] = [:]
    /// Recording phone: no microphone access or no input; the session goes on without audio.
    private(set) var isMicrophoneUnavailable = false

    /// Recording phone: whether microphone frames are sent (Mute in live, the listening control in the debrief).
    var isMicrophoneOn = true {
        didSet { audio?.isSendingMicrophone = isMicrophoneOn }
    }
    /// Patient phone: the role brief's AirPods toggle; off means cues on screen only.
    var whispersCues = true

    private let transport: any LiveTransport
    @ObservationIgnored private var audio: LiveAudio?
    @ObservationIgnored private var eventsTask: Task<Void, Never>?
    /// The furthest phase this phone asked for; re-sent once after (re)connecting if the server is behind.
    @ObservationIgnored private var requestedPhase: SessionPhase = .waiting
    /// Only the first state after a (re)connect triggers a re-send: the backend answers a refused request with a state.
    @ObservationIgnored private var isResyncing = true
    /// The audio id whose binary frames are arriving, and whether they are played.
    @ObservationIgnored private var openAudio: (id: Int, isPlayed: Bool, hasStarted: Bool)?

    init(role: Role, partner: PartnerKind, transport: any LiveTransport, audio: LiveAudio? = nil) {
        self.role = role
        self.partner = partner
        self.transport = transport
        self.audio = audio
    }

    func connect() {
        guard eventsTask == nil else { return }
        let events = transport.events()
        eventsTask = Task { [weak self] in
            for await event in events {
                self?.handle(event)
            }
        }
    }

    /// Sends what is queued, stops audio and ends the socket.
    func close() {
        transport.close()
        audio?.stop()
        audio = nil
    }

    /// The phone that records and starts the role-play: always the doctor phone (API.md §1).
    var isRecordingPhone: Bool { role == .doctor }

    // MARK: Sending

    func startLive() { request(.live) }
    func endLive() { request(.debrief) }
    func endDebrief() { request(.finished) }

    func setTopic(_ id: String, isDone: Bool) {
        topicStates[id] = isDone
        transport.send(.topic(id: id, isDone: isDone))
    }

    /// Doctor phone, when its live screen appears: starts the role-play, then the microphone. The patient phone follows the phase.
    func startRolePlay() async {
        guard isRecordingPhone else { return }
        startLive()
        await startMicrophone()
    }

    /// Recording phone: asks for the microphone and streams it; the session goes on without audio if it is denied.
    func startMicrophone() async {
        guard isRecordingPhone, let audio else { return }
        let transport = transport
        let granted = await audio.startMicrophone { frame in transport.send(audio: frame) }
        isMicrophoneUnavailable = !granted
        audio.isSendingMicrophone = isMicrophoneOn
    }

    private func request(_ phase: SessionPhase) {
        guard phase > requestedPhase else { return }
        requestedPhase = phase
        if let message = ClientMessage(requesting: phase) {
            transport.send(message)
        }
    }

    // MARK: Receiving

    func handle(_ event: TransportEvent) {
        switch event {
        case .text(let text):
            guard let message = ServerMessage.parse(text) else { return }
            apply(message)
        case .audio(let data):
            playFrame(data)
        case .disconnected:
            isConnected = false
            isResyncing = true
            openAudio = nil
        }
    }

    func apply(_ message: ServerMessage) {
        switch message {
        case .state(let phase, let peerJoined, let liveSeconds):
            isConnected = true
            self.phase = phase
            self.peerJoined = peerJoined
            self.liveSeconds = liveSeconds
            if isResyncing, phase < requestedPhase, let message = ClientMessage(requesting: requestedPhase) {
                transport.send(message)
            }
            isResyncing = false
        case .cue(_, let cue, _):
            self.cue = cue
        case .roleScore(let score):
            roleScore = score
        case .audioStart(let id, let kind, let sampleRate):
            let isPlayed = audio != nil && (kind == .patientVoice || whispersCues)
            openAudio = (id, isPlayed, false)
            if isPlayed { audio?.beginPlayback(sampleRate: sampleRate) }
        case .audioEnd(let id):
            if openAudio?.id == id { openAudio = nil }
        case .audioClear:
            openAudio = nil
            audio?.clearPlayback()
        case .speaking(let active):
            isAISpeaking = active
        case .turn(let turn):
            insertOrReplace(turn)
        case .topic(let id, let isDone):
            topicStates[id] = isDone
        case .error(let message):
            print("Co-Star backend error: \(message)")
        }
    }

    /// A known id is a role correction or a replay after reconnect; new ids nearly always come last.
    private func insertOrReplace(_ turn: TranscriptTurn) {
        if let index = transcript.firstIndex(where: { $0.id == turn.id }) {
            if transcript[index] != turn { transcript[index] = turn }
        } else {
            let index = transcript.lastIndex(where: { $0.id < turn.id }).map { $0 + 1 } ?? 0
            transcript.insert(turn, at: index)
        }
    }

    private func playFrame(_ data: Data) {
        guard let open = openAudio, open.isPlayed, let audio else { return }
        audio.play(pcm16: data)
        if !open.hasStarted {
            openAudio?.hasStarted = true
            transport.send(.playbackStarted(audioID: open.id))
        }
    }
}
