import Foundation
import Synchronization
import Testing
@testable import CoStar

struct ServerMessageTests {
    @Test func state() {
        #expect(ServerMessage.parse(#"{"type":"state","phase":"debrief","peerJoined":true,"liveSeconds":42}"#)
                == .state(phase: .debrief, peerJoined: true, liveSeconds: 42))
    }

    @Test func cue() {
        #expect(ServerMessage.parse(#"{"type":"cue","id":3,"topic":"Smoking","keyword":"A few times a week","spoken":false}"#)
                == .cue(id: 3, cue: LiveCue(topic: "Smoking", keyword: "A few times a week"), spoken: false))
    }

    @Test func audioMessages() {
        #expect(ServerMessage.parse(#"{"type":"audio_start","audioId":7,"kind":"patient_voice","sampleRate":24000}"#)
                == .audioStart(audioID: 7, kind: .patientVoice, sampleRate: 24_000))
        #expect(ServerMessage.parse(#"{"type":"audio_start","audioId":8,"kind":"cue","sampleRate":24000}"#)
                == .audioStart(audioID: 8, kind: .cue, sampleRate: 24_000))
        #expect(ServerMessage.parse(#"{"type":"role_score","score":74}"#) == .roleScore(74))
        #expect(ServerMessage.parse(#"{"type":"role_score","score":140}"#) == .roleScore(100))
        #expect(ServerMessage.parse(#"{"type":"audio_end","audioId":7}"#) == .audioEnd(audioID: 7))
        #expect(ServerMessage.parse(#"{"type":"audio_clear"}"#) == .audioClear)
    }

    @Test func speakingTopicAndError() {
        #expect(ServerMessage.parse(#"{"type":"speaking","active":true}"#) == .speaking(active: true))
        #expect(ServerMessage.parse(#"{"type":"topic","id":"missed","isDone":true}"#) == .topic(id: "missed", isDone: true))
        #expect(ServerMessage.parse(#"{"type":"error","message":"Deepgram down"}"#) == .error(message: "Deepgram down"))
    }

    @Test func turn() {
        #expect(ServerMessage.parse(#"{"type":"turn","id":4,"speaker":"patient","seconds":73,"text":"Here, in the middle."}"#)
            == .turn(TranscriptTurn(id: 4, speaker: .patient, seconds: 73, text: "Here, in the middle.")))
        #expect(ServerMessage.parse(#"{"type":"turn","id":4,"speaker":"nurse","seconds":73,"text":"?"}"#) == nil)
    }

    @Test(arguments: [#"{"type":"future_thing"}"#, "not json", #"{"type":"state","phase":"paused","peerJoined":true}"#, #"{"phase":"live"}"#])
    func unknownOrMalformedIsIgnored(text: String) {
        #expect(ServerMessage.parse(text) == nil)
    }

    @Test func clientMessagesMatchContract() {
        #expect(ClientMessage.startLive.json == #"{"type":"start_live"}"#)
        #expect(ClientMessage.endLive.json == #"{"type":"end_live"}"#)
        #expect(ClientMessage.endDebrief.json == #"{"type":"end_debrief"}"#)
        #expect(ClientMessage.topic(id: "missed", isDone: true).json == #"{"id":"missed","isDone":true,"type":"topic"}"#)
        #expect(ClientMessage.playbackStarted(audioID: 7).json == #"{"audioId":7,"type":"playback_started"}"#)
    }
}

struct PairingCodeScanTests {
    @Test func readsQRContentAndPlainDigits() {
        let code = PairingCode(digits: "482913")
        #expect(PairingCode(scanned: code.qrContent) == code)
        #expect(PairingCode(scanned: "482913") == code)
        #expect(PairingCode(scanned: " 482913 ") == code)
    }

    @Test(arguments: ["12345", "1234567", "abcdef", "https://example.com", "costar://join?code=12ab56", "٤٨٢٩١٣"])
    func rejectsOtherContent(text: String) {
        #expect(PairingCode(scanned: text) == nil)
    }
}

@MainActor
struct PhaseNavigationTests {
    @Test func debriefIsPushedOnceFromEitherLiveScreen() {
        #expect(AppRouter.route(after: .debrief, path: [.roleBrief, .pairShowCode, .patientLive], sessionID: "s") == .debrief)
        #expect(AppRouter.route(after: .debrief, path: [.joinScan, .caseIntro, .doctorLive], sessionID: "s") == .debrief)
        #expect(AppRouter.route(after: .debrief, path: [.caseIntro, .doctorLive, .debrief], sessionID: "s") == nil)
        #expect(AppRouter.route(after: .debrief, path: [.caseIntro, .doctorLive, .debrief, .feedback("s")], sessionID: "s") == nil)
    }

    @Test func finishedPushesFeedbackOnce() {
        #expect(AppRouter.route(after: .finished, path: [.doctorLive, .debrief], sessionID: "s") == .feedback("s"))
        #expect(AppRouter.route(after: .finished, path: [.doctorLive, .debrief, .feedback("s")], sessionID: "s") == nil)
        #expect(AppRouter.route(after: .finished, path: [.debrief], sessionID: nil) == nil)
    }

    @Test func waitingAndLiveDoNotNavigate() {
        #expect(AppRouter.route(after: .waiting, path: [.pairShowCode], sessionID: "s") == nil)
        #expect(AppRouter.route(after: .live, path: [.pairShowCode], sessionID: "s") == nil)
    }

    @Test func otherPhoneEndingMovesThisPhoneThrough() async throws {
        let router = AppRouter()
        router.startPatientJourney(with: SampleData.thomas)
        try await router.session?.create(using: SampleCoStarService())
        router.push(.pairShowCode)
        router.push(.patientLive)
        router.follow(.debrief)
        router.follow(.debrief)
        #expect(router.path == [.roleBrief, .pairShowCode, .patientLive, .debrief])
        router.follow(.finished)
        #expect(router.path.last == .feedback(SampleData.latestSessionID))
        #expect(router.path.count == 5)
    }
}

@MainActor
struct LiveConnectionTests {
    private func connection(role: Role = .patient, partner: PartnerKind = .partner) -> (LiveConnection, RecordingTransport) {
        let transport = RecordingTransport()
        return (LiveConnection(role: role, partner: partner, transport: transport), transport)
    }

    @Test func stateUpdatesPhaseAndPeer() {
        let (live, _) = connection()
        #expect(!live.isConnected)
        live.handle(.text(#"{"type":"state","phase":"live","peerJoined":true,"liveSeconds":12}"#))
        #expect(live.isConnected)
        #expect(live.phase == .live)
        #expect(live.peerJoined)
        #expect(live.liveSeconds == 12)
        live.handle(.disconnected)
        #expect(!live.isConnected)
    }

    @Test func cueTopicAndSpeaking() {
        let (live, _) = connection()
        live.apply(.cue(id: 1, cue: LiveCue(topic: "Smoking", keyword: "Sometimes"), spoken: true))
        live.apply(.topic(id: "missed", isDone: true))
        live.apply(.speaking(active: true))
        #expect(live.roleScore == nil)
        live.apply(.roleScore(74))
        #expect(live.roleScore == 74)
        #expect(live.cue == LiveCue(topic: "Smoking", keyword: "Sometimes"))
        #expect(live.topicStates == ["missed": true])
        #expect(live.isAISpeaking)
    }

    @Test func transcriptTurnsAreOrderedAndReplacedByID() {
        let (live, _) = connection(role: .doctor)
        live.handle(.text(#"{"type":"turn","id":0,"speaker":"doctor","seconds":1,"text":"Good morning."}"#))
        live.handle(.text(#"{"type":"turn","id":2,"speaker":"doctor","seconds":5,"text":"How can I help?"}"#))
        live.handle(.text(#"{"type":"turn","id":1,"speaker":"patient","seconds":3,"text":"Morning."}"#))
        #expect(live.transcript.map(\.id) == [0, 1, 2])
        // A role correction, then the replay after a reconnect: same ids, no duplicates.
        live.handle(.text(#"{"type":"turn","id":2,"speaker":"patient","seconds":5,"text":"How can I help?"}"#))
        live.handle(.disconnected)
        live.handle(.text(#"{"type":"turn","id":0,"speaker":"doctor","seconds":1,"text":"Good morning."}"#))
        #expect(live.transcript.map(\.id) == [0, 1, 2])
        #expect(live.transcript[2].speaker == .patient)
    }

    @Test func phaseRequestIsSentOnceAndRepeatedOnlyAfterReconnect() {
        let (live, transport) = connection(role: .doctor)
        live.apply(.state(phase: .live, peerJoined: true, liveSeconds: 0))
        live.endLive()
        live.endLive()
        #expect(transport.sent == [.endLive])
        // The backend answers a refused or repeated request with its state; that must not start a loop.
        live.apply(.state(phase: .live, peerJoined: true, liveSeconds: 5))
        #expect(transport.sent == [.endLive])
        // After a reconnect the server has not seen end_live, so it goes out once more.
        live.handle(.disconnected)
        live.apply(.state(phase: .live, peerJoined: true, liveSeconds: 9))
        live.apply(.state(phase: .live, peerJoined: true, liveSeconds: 9))
        #expect(transport.sent == [.endLive, .endLive])
        live.apply(.state(phase: .debrief, peerJoined: true, liveSeconds: 9))
        #expect(transport.sent == [.endLive, .endLive])
    }

    @Test func requestBeforeFirstStateIsRepeatedOnce() {
        let (live, transport) = connection(role: .doctor)
        live.startLive()
        live.apply(.state(phase: .waiting, peerJoined: true, liveSeconds: 0))
        live.apply(.state(phase: .waiting, peerJoined: true, liveSeconds: 0))
        #expect(transport.sent == [.startLive, .startLive])
    }

    @Test(arguments: [(Role.patient, PartnerKind.partner, false), (.doctor, .partner, true), (.doctor, .ai, true)])
    func recordingPhoneFollowsAPI(role: Role, partner: PartnerKind, records: Bool) {
        let (live, _) = connection(role: role, partner: partner)
        #expect(live.isRecordingPhone == records)
    }

    @Test(arguments: [PartnerKind.partner, .ai])
    func onlyTheDoctorPhoneStartsTheRolePlay(partner: PartnerKind) async {
        let (doctor, doctorTransport) = connection(role: .doctor, partner: partner)
        await doctor.startRolePlay()
        #expect(doctorTransport.sent == [.startLive])
        let (patient, patientTransport) = connection(role: .patient, partner: .partner)
        await patient.startRolePlay()
        #expect(patientTransport.sent.isEmpty)
    }

    @MainActor
    @Test func patientPhoneNeverAsksForTheMicrophone() async throws {
        let session = PracticeSession(role: .patient, partner: .partner, patientCase: SampleData.thomas)
        try await session.create(using: SampleCoStarService())
        await session.live?.startRolePlay()
        await session.live?.startMicrophone()
        // Nothing was attempted, so there is no prompt and no "microphone off" state.
        #expect(session.live?.isMicrophoneUnavailable == false)
        session.disconnect()
    }

    @Test func localTopicTickIsSentAndShown() {
        let (live, transport) = connection()
        live.setTopic("next", isDone: true)
        #expect(transport.sent == [.topic(id: "next", isDone: true)])
        #expect(live.topicStates["next"] == true)
    }

    @Test func audioWithoutPlayerIsDropped() {
        let (live, transport) = connection()
        live.apply(.audioStart(audioID: 7, kind: .cue, sampleRate: 24_000))
        live.handle(.audio(Data(count: 960)))
        #expect(transport.sent.isEmpty)
    }

    @Test func sampleTransportSimulatesPartnerAndPhases() async throws {
        let service = SampleCoStarService(cueInterval: .milliseconds(10), pairingDelay: .milliseconds(10),
                                          turnInterval: .milliseconds(10))
        let live = LiveConnection(role: .doctor, partner: .partner, transport: service.liveTransport(for: "s", role: .doctor))
        live.connect()
        try await waitUntil { live.peerJoined }
        live.startLive()
        try await waitUntil { live.phase == .live }
        try await waitUntil { live.transcript.count >= 2 }
        #expect(live.transcript.map(\.id) == SampleData.thomasTranscript.prefix(live.transcript.count).map(\.id))
        live.endLive()
        try await waitUntil { live.phase == .debrief }
        live.close()
    }

    private func waitUntil(_ condition: () -> Bool) async throws {
        for _ in 0..<200 where !condition() {
            try await Task.sleep(for: .milliseconds(10))
        }
        #expect(condition())
    }
}

private final class RecordingTransport: LiveTransport {
    private let messages = Mutex<[ClientMessage]>([])

    var sent: [ClientMessage] { messages.withLock { $0 } }

    func events() -> AsyncStream<TransportEvent> { AsyncStream { _ in } }
    func send(_ message: ClientMessage) { messages.withLock { $0.append(message) } }
    func send(audio: Data) {}
    func close() {}
}

struct PainAreaTests {
    @Test func cueLightsTheFactsItsAnswerNames() {
        let thomas = SampleData.thomas
        #expect(PainArea.areas(of: LiveCue(topic: "Pain duration", keyword: "2 weeks, stairs"), in: thomas) == [.since, .trigger])
        #expect(PainArea.areas(of: LiveCue(topic: "Breathless?", keyword: "Breathless, only on stairs"), in: thomas) == [.trigger])
        #expect(PainArea.areas(of: LiveCue(topic: "Where?", keyword: "Centre of chest"), in: thomas) == [.location])
        #expect(PainArea.areas(of: LiveCue(topic: "Smoking", keyword: "A few times a week"), in: thomas).isEmpty)
    }
}
