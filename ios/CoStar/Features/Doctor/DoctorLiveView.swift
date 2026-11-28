// Owned by: Doctor agent. Inputs: none (AppRouter and PracticeSession from the environment). Back button hidden by RootView.
import SwiftUI
import UIKit

struct DoctorLiveView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass

    @State private var isConfirmingEnd = false
    /// Open by default; a student who folds it away keeps it folded in later sessions.
    @AppStorage("doctorTranscriptOpen") private var isTranscriptOpen = true

    /// Muted means no microphone frames are sent.
    private var isMuted: Binding<Bool> {
        Binding(get: { !(session.live?.isMicrophoneOn ?? true) }, set: { session.live?.isMicrophoneOn = !$0 })
    }

    /// With the AI patient the rings follow its voice; a partner may speak any time.
    private var isPatientSpeaking: Bool {
        session.partner == .partner || session.live?.isAISpeaking ?? true
    }

    private var transcript: [TranscriptTurn] { session.live?.transcript ?? [] }

    /// The avatar makes room only once there is something to read; before the first turn the screen stays as it was.
    private var showsTranscript: Bool { isTranscriptOpen && !transcript.isEmpty }

    private var avatarDiameter: CGFloat {
        guard showsTranscript else { return 168 }
        return horizontalSizeClass == .regular ? 120 : 72
    }

    var body: some View {
        let patientCase = session.patientCase
        DoctorFittingScroll {
            VStack(spacing: showsTranscript ? 14 : 22) {
                Spacer(minLength: showsTranscript ? 8 : 24)
                SpeakingAvatar(initials: patientCase.initials, name: patientCase.name, isSpeaking: isPatientSpeaking,
                               diameter: avatarDiameter)
                Text(patientCase.name)
                    .font(showsTranscript ? .title2.bold() : .title.bold())
                if session.live?.isMicrophoneUnavailable == true {
                    MicrophoneUnavailableNote()
                }
                if showsTranscript {
                    LiveTranscriptPanel(turns: transcript, patientName: patientCase.name)
                        // Ideal height is what the fit check uses; when it fits, the panel takes all space left.
                        .frame(minHeight: 120, idealHeight: 160, maxHeight: .infinity)
                        .layoutPriority(1)
                        .transition(reduceMotion ? .opacity : .opacity.combined(with: .scale(scale: 0.97, anchor: .bottom)))
                } else {
                    Spacer(minLength: 24)
                    if isTranscriptOpen {
                        TranscriptPlaceholder()
                            .transition(.opacity)
                    }
                }
                TranscriptToggle(isOpen: $isTranscriptOpen)
                LiveElapsedTime(seconds: session.elapsedSeconds, isOverTime: session.isOverTime)
                    .padding(.bottom, 8)
            }
            .padding(.horizontal)
            .readableWidth()
            .animation(reduceMotion ? nil : .smooth(duration: 0.4), value: showsTranscript)
            .animation(.easeInOut(duration: 0.2), value: isTranscriptOpen)
        }
        .toolbarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .principal) {
                LiveIndicator()
            }
        }
        .safeAreaBar(edge: .bottom) {
            GlassEffectContainer {
                HStack(spacing: 14) {
                    Toggle(isOn: isMuted) {
                        Label("Mute", systemImage: isMuted.wrappedValue ? "mic.slash.fill" : "mic.fill")
                    }
                    .toggleStyle(.button)
                    .labelStyle(.iconOnly)
                    .contentTransition(.symbolEffect(.replace))
                    .buttonStyle(.glass)
                    .buttonBorderShape(.circle)
                    .accessibilityLabel("Mute Microphone")
                    .accessibilityValue(isMuted.wrappedValue ? "Muted" : "Not muted")

                    Button(role: .destructive) {
                        isConfirmingEnd = true
                    } label: {
                        Text("End")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.glassProminent)
                    .buttonBorderShape(.capsule)
                    .tint(.red)
                    // The destructive role tints the label pink; keep it white on red.
                    .foregroundStyle(.white)
                    .confirmationDialog("End Session?", isPresented: $isConfirmingEnd, titleVisibility: .visible) {
                        Button("End Session", role: .destructive) {
                            session.live?.endLive()
                            router.follow(.debrief)
                        }
                    } message: {
                        Text("The conversation ends and the debrief starts.")
                    }
                }
                .controlSize(.extraLarge)
            }
            // Keeps the End button from stretching across the iPad; a no-op on iPhone.
            .readableWidth(520)
            .padding(.horizontal)
        }
        // This phone is the only microphone: it starts the role-play and records.
        .task { await session.live?.startRolePlay() }
        // A phone that reconnects takes the server's clock.
        .onChange(of: session.live?.liveSeconds) { _, seconds in
            if let seconds { session.elapsedSeconds = seconds }
        }
        .task {
            // Counts the session up once per second while this screen is visible.
            let clock = ContinuousClock()
            while true {
                do { try await clock.sleep(for: .seconds(1)) } catch { return }
                // The clock runs with the role-play phase, which this screen starts.
                if session.live.map({ $0.phase == .live }) ?? true {
                    session.elapsedSeconds += 1
                }
            }
        }
        // Keeps the phone awake during the conversation.
        .onAppear { UIApplication.shared.isIdleTimerDisabled = true }
        .onDisappear { UIApplication.shared.isIdleTimerDisabled = false }
    }
}

/// Red dot plus the word "Live", so the state never depends on color alone.
private struct LiveIndicator: View {
    var body: some View {
        HStack(spacing: 8) {
            LiveDot()
            Text("Live")
                .font(.subheadline.weight(.semibold))
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Live session")
    }
}

/// The patient's initials in a soft circle with rings showing they are speaking.
private struct SpeakingAvatar: View {
    let initials: String
    let name: String
    var isSpeaking = true
    /// 168 on its own; smaller while the transcript is open.
    var diameter: CGFloat = 168

    @ScaledMetric(relativeTo: .largeTitle) private var initialsSize = 54

    var body: some View {
        ZStack {
            if isSpeaking {
                PulsingRings()
                    .transition(.opacity)
            }
            Circle()
                .fill(.fill.secondary)
            Text(initials)
                .font(.system(size: min(initialsSize, 72), weight: .semibold, design: .rounded))
                .foregroundStyle(.secondary)
        }
        .frame(width: 168, height: 168)
        // Scaling the full-size avatar keeps the resize one smooth motion, initials and rings included.
        .scaleEffect(diameter / 168)
        .frame(width: diameter, height: diameter)
        .padding(diameter * 40 / 168)
        .animation(.easeInOut, value: isSpeaking)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(isSpeaking ? "\(name) is speaking" : name)
        .accessibilityAddTraits(.isImage)
    }
}

/// Large running time; past the case length it dims and says so in words.
private struct LiveElapsedTime: View {
    let seconds: Int
    let isOverTime: Bool

    @ScaledMetric(relativeTo: .largeTitle) private var size = 56

    var body: some View {
        VStack(spacing: 6) {
            Text(ElapsedTime.format(seconds))
                .font(.system(size: size, weight: .regular, design: .rounded))
                .monospacedDigit()
                .contentTransition(.numericText(value: Double(seconds)))
                .foregroundStyle(isOverTime ? .secondary : .primary)
                .animation(.default, value: seconds)
            if isOverTime {
                Label("Over Time", systemImage: "timer")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(.secondary)
                    .transition(.opacity)
            }
        }
        .animation(.easeInOut, value: isOverTime)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Elapsed time")
        .accessibilityValue(accessibilityValue)
    }

    private var accessibilityValue: String {
        let duration = Duration.seconds(seconds).formatted(.units(allowed: [.minutes, .seconds], width: .wide))
        return isOverTime ? "\(duration), over time" : duration
    }
}

#Preview {
    NavigationStack {
        DoctorLiveView()
    }
    .previewEnvironment(elapsedSeconds: SampleData.previewLiveElapsedSeconds)
}

#Preview("Live Transcript") {
    @Previewable @State var session = PracticeSession(role: .doctor, partner: .ai, patientCase: SampleData.thomas)
    NavigationStack {
        DoctorLiveView()
    }
    .environment(AppRouter())
    .environment(session)
    // The sample backend sends a transcript turn every few seconds once live; start_live only, no microphone in previews.
    .task {
        try? await session.create(using: SampleCoStarService(turnInterval: .seconds(2)))
        session.live?.startLive()
    }
}
