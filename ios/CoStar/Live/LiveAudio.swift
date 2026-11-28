import AVFoundation
import Synchronization

/// Audio of one live session. The doctor phone records (and in an AI session plays the patient's voice with echo
/// cancellation); the patient phone only plays cues, so its AirPods stay in high-quality playback.
@MainActor
final class LiveAudio {
    enum Mode {
        case patient
        case doctorWithPartner
        case doctorWithAI
    }

    private let mode: Mode
    private let engine = AVAudioEngine()
    private let player = AVAudioPlayerNode()
    private var playbackFormat: AVAudioFormat?
    private var isMicrophoneRunning = false
    private let gate = MicrophoneGate()

    init(mode: Mode) {
        self.mode = mode
    }

    var isSendingMicrophone: Bool {
        get { gate.isOpen }
        set { gate.isOpen = newValue }
    }

    // MARK: Microphone

    /// Asks for access and starts streaming 16 kHz frames to `send`. False when access is denied or there is no input.
    func startMicrophone(send: @escaping @Sendable (Data) -> Void) async -> Bool {
        guard mode != .patient else { return false }
        guard !isMicrophoneRunning else { return true }
        guard await AVAudioApplication.requestRecordPermission() else { return false }
        do {
            try configureSession()
            engine.stop()
            if mode == .doctorWithAI {
                // Echo cancellation, so the AI patient's voice from the speaker is not sent back as the doctor.
                try? engine.inputNode.setVoiceProcessingEnabled(true)
                connectPlayer(sampleRate: 24_000)
            }
            let input = engine.inputNode
            let format = input.outputFormat(forBus: 0)
            guard format.channelCount > 0, format.sampleRate > 0,
                  let chunker = MicrophoneChunker(inputFormat: format, gate: gate, send: send) else { return false }
            input.installTap(onBus: 0, bufferSize: 1024, format: format, block: Self.tapBlock(for: chunker))
            isMicrophoneRunning = true
            try startEngine()
            return true
        } catch {
            print("Co-Star microphone failed: \(error)")
            return false
        }
    }

    /// Built outside the main actor: the tap runs on the audio thread.
    private nonisolated static func tapBlock(for chunker: MicrophoneChunker) -> AVAudioNodeTapBlock {
        { buffer, _ in chunker.process(buffer) }
    }

    // MARK: Playback

    /// Prepares the player for 16-bit mono PCM at `sampleRate`.
    func beginPlayback(sampleRate: Double) {
        guard mode != .doctorWithPartner else { return }
        do {
            connectPlayer(sampleRate: sampleRate)
            if !engine.isRunning {
                try configureSession()
                try startEngine()
            }
        } catch {
            print("Co-Star playback failed: \(error)")
        }
    }

    private func connectPlayer(sampleRate: Double) {
        guard playbackFormat?.sampleRate != sampleRate,
              let format = AVAudioFormat(standardFormatWithSampleRate: sampleRate, channels: 1) else { return }
        if playbackFormat == nil { engine.attach(player) }
        engine.connect(player, to: engine.mainMixerNode, format: format)
        playbackFormat = format
    }

    /// Schedules one binary frame: 16-bit little-endian mono samples.
    func play(pcm16 data: Data) {
        guard let format = playbackFormat, engine.isRunning else { return }
        let count = data.count / 2
        guard count > 0, let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(count)),
              let channel = buffer.floatChannelData?[0] else { return }
        buffer.frameLength = AVAudioFrameCount(count)
        data.withUnsafeBytes { raw in
            for index in 0..<count {
                let sample = Int16(littleEndian: raw.loadUnaligned(fromByteOffset: index * 2, as: Int16.self))
                channel[index] = Float(sample) / 32_768
            }
        }
        player.scheduleBuffer(buffer)
        if !player.isPlaying { player.play() }
    }

    /// Drops everything scheduled at once (the doctor started to speak).
    func clearPlayback() {
        player.stop()
    }

    func stop() {
        gate.isOpen = false
        player.stop()
        engine.stop()
        if isMicrophoneRunning {
            engine.inputNode.removeTap(onBus: 0)
            isMicrophoneRunning = false
        }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }

    // MARK: Session

    private func configureSession() throws {
        let session = AVAudioSession.sharedInstance()
        switch mode {
        case .patient:
            // Playback only: AirPods stay on the high-quality route because this phone never records.
            try session.setCategory(.playback, mode: .spokenAudio)
        case .doctorWithPartner:
            // No Bluetooth options: the phone on the table records with its own microphone.
            try session.setCategory(.playAndRecord, mode: .default, options: [.defaultToSpeaker])
        case .doctorWithAI:
            try session.setCategory(.playAndRecord, mode: .voiceChat, options: [.defaultToSpeaker])
        }
        try session.setActive(true)
    }

    private func startEngine() throws {
        guard !engine.isRunning else { return }
        engine.prepare()
        try engine.start()
    }
}

/// Whether microphone frames go out; read on the audio thread, set on the main actor.
final class MicrophoneGate: Sendable {
    private let open = Mutex(false)

    var isOpen: Bool {
        get { open.withLock { $0 } }
        set { open.withLock { $0 = newValue } }
    }
}

/// Converts microphone buffers to 16 kHz mono 16-bit PCM and emits 80 ms frames. Used only on the audio thread.
final class MicrophoneChunker: @unchecked Sendable {
    static let frameBytes = 1_280 * 2

    private let converter: AVAudioConverter
    private let outputFormat: AVAudioFormat
    private let gate: MicrophoneGate
    private let send: @Sendable (Data) -> Void
    private var pending = Data()

    init?(inputFormat: AVAudioFormat, gate: MicrophoneGate, send: @escaping @Sendable (Data) -> Void) {
        guard let outputFormat = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true),
              let converter = AVAudioConverter(from: inputFormat, to: outputFormat) else { return nil }
        converter.downmix = true
        self.converter = converter
        self.outputFormat = outputFormat
        self.gate = gate
        self.send = send
    }

    func process(_ buffer: AVAudioPCMBuffer) {
        guard gate.isOpen else {
            pending.removeAll()
            return
        }
        let ratio = outputFormat.sampleRate / buffer.format.sampleRate
        let capacity = AVAudioFrameCount(Double(buffer.frameLength) * ratio) + 16
        guard let output = AVAudioPCMBuffer(pcmFormat: outputFormat, frameCapacity: capacity) else { return }
        let input = OneShotInput(buffer)
        var error: NSError?
        converter.convert(to: output, error: &error) { _, status in input.next(status) }
        guard error == nil, output.frameLength > 0, let samples = output.int16ChannelData?[0] else { return }
        pending.append(UnsafeBufferPointer(start: samples, count: Int(output.frameLength)))
        while pending.count >= Self.frameBytes {
            send(Data(pending.prefix(Self.frameBytes)))
            pending.removeFirst(Self.frameBytes)
        }
    }
}

/// Hands the converter one buffer per call, then reports "no data now" so it keeps its resampling state.
private final class OneShotInput: @unchecked Sendable {
    private var buffer: AVAudioPCMBuffer?

    init(_ buffer: AVAudioPCMBuffer) {
        self.buffer = buffer
    }

    func next(_ status: UnsafeMutablePointer<AVAudioConverterInputStatus>) -> AVAudioBuffer? {
        guard let buffer else {
            status.pointee = .noDataNow
            return nil
        }
        self.buffer = nil
        status.pointee = .haveData
        return buffer
    }
}
