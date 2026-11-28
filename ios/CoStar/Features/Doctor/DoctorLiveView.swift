// Owned by: Doctor agent. Inputs: none (AppRouter and PracticeSession from the environment). Back button hidden by RootView.
import SwiftUI
import UIKit

struct DoctorLiveView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session

    @State private var isMuted = false
    @State private var isConfirmingEnd = false

    var body: some View {
        let patientCase = session.patientCase
        DoctorFittingScroll {
            VStack(spacing: 22) {
                Spacer(minLength: 24)
                SpeakingAvatar(initials: patientCase.initials, name: patientCase.name)
                Text(patientCase.name)
                    .font(.title.bold())
                Spacer(minLength: 24)
                LiveElapsedTime(seconds: session.elapsedSeconds, isOverTime: session.isOverTime)
                    .padding(.bottom, 8)
            }
            .padding(.horizontal)
            .frame(maxWidth: .infinity)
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
                    Toggle(isOn: $isMuted) {
                        Label("Mute", systemImage: isMuted ? "mic.slash.fill" : "mic.fill")
                    }
                    .toggleStyle(.button)
                    .labelStyle(.iconOnly)
                    .contentTransition(.symbolEffect(.replace))
                    .buttonStyle(.glass)
                    .buttonBorderShape(.circle)
                    .accessibilityLabel("Mute Microphone")
                    .accessibilityValue(isMuted ? "Muted" : "Not muted")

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
                            router.push(.debrief)
                        }
                    } message: {
                        Text("The conversation ends and the debrief starts.")
                    }
                }
                .controlSize(.extraLarge)
            }
            .padding(.horizontal)
        }
        .task {
            // Counts the session up once per second while this screen is visible.
            let clock = ContinuousClock()
            while true {
                do { try await clock.sleep(for: .seconds(1)) } catch { return }
                session.elapsedSeconds += 1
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

    @ScaledMetric(relativeTo: .largeTitle) private var initialsSize = 54

    var body: some View {
        ZStack {
            PulsingRings()
            Circle()
                .fill(.fill.secondary)
            Text(initials)
                .font(.system(size: min(initialsSize, 72), weight: .semibold, design: .rounded))
                .foregroundStyle(.secondary)
        }
        .frame(width: 168, height: 168)
        .padding(40)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(name) is speaking")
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
