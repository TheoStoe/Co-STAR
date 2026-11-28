// Owned by: Patient agent. Inputs: none (AppRouter, PracticeSession and coStarService from the environment). Back button hidden by RootView.
import SwiftUI
import UIKit

struct PatientLiveView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session

    @State private var tab: LiveTab = .pain
    @State private var isConfirmingEnd = false

    var body: some View {
        let patientCase = session.patientCase
        ScrollView {
            VStack(spacing: 16) {
                Picker("View", selection: $tab) {
                    ForEach(LiveTab.allCases) { tab in
                        Text(tab.title).tag(tab)
                    }
                }
                .pickerStyle(.tabs)

                switch tab {
                case .pain: PainTab(patientCase: patientCase)
                case .profile: ProfileTab(patientCase: patientCase)
                }
            }
            .padding(.horizontal)
            .padding(.bottom)
        }
        .scrollBounceBehavior(.basedOnSize)
        .navigationTitle(patientCase.name)
        .toolbarTitleDisplayMode(.large)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button("End", role: .destructive) {
                    isConfirmingEnd = true
                }
                .confirmationDialog("End Session?", isPresented: $isConfirmingEnd, titleVisibility: .visible) {
                    Button("End Session", role: .destructive) {
                        session.live?.endLive()
                        router.follow(.debrief)
                    }
                }
            }
        }
        .safeAreaBar(edge: .bottom) {
            VStack(spacing: 12) {
                CueCard(cue: session.live?.cue, isConnected: session.live?.isConnected ?? true)
                if session.live?.isMicrophoneUnavailable == true {
                    MicrophoneUnavailableNote()
                }
                ElapsedTimeLine(seconds: session.elapsedSeconds)
            }
            .padding(.horizontal)
        }
        // In a partner session this phone records: it starts the role-play and the microphone.
        .task { await session.live?.startRolePlay() }
        // Keeps the recording phone awake during the conversation.
        .onAppear { UIApplication.shared.isIdleTimerDisabled = true }
        .onDisappear { UIApplication.shared.isIdleTimerDisabled = false }
        // A phone that reconnects takes the server's clock.
        .onChange(of: session.live?.liveSeconds) { _, seconds in
            if let seconds { session.elapsedSeconds = seconds }
        }
        .task {
            // Deadline-based ticks so the clock does not drift; the task is cancelled when the screen disappears.
            let clock = ContinuousClock()
            var deadline = clock.now
            while true {
                deadline += .seconds(1)
                do { try await clock.sleep(until: deadline) } catch { return }
                // The clock runs with the role-play phase, not with this screen.
                if session.live.map({ $0.phase == .live }) ?? true {
                    session.elapsedSeconds += 1
                }
            }
        }
    }
}

private enum LiveTab: String, CaseIterable, Identifiable {
    case pain
    case profile

    var id: Self { self }

    var title: String {
        switch self {
        case .pain: "Pain"
        case .profile: "Profile"
        }
    }
}

/// Grouped content surface for cards on this screen; content, so never glass.
private extension View {
    func liveCard(cornerRadius: CGFloat = 22) -> some View {
        background(Color(.secondarySystemBackground), in: .rect(cornerRadius: cornerRadius))
    }
}

/// Body figure next to the three pain facts; stacked at accessibility text sizes.
private struct PainTab: View {
    let patientCase: PatientCase

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(spacing: 12))
            : AnyLayout(HStackLayout(spacing: 12))
        layout {
            PainBodyFigure(accessibilityDescription: patientCase.painLocation)
                .frame(width: 132, height: 330)
                .padding(.vertical, 10)
                .padding(.horizontal, 14)
                .liveCard(cornerRadius: 32)

            VStack(spacing: 10) {
                ForEach(patientCase.painFacts) { fact in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(fact.label)
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                        Text(fact.value)
                            .font(.title.bold())
                            .monospacedDigit()
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 14)
                    .liveCard()
                    .accessibilityElement(children: .combine)
                }
            }
        }
        // Lets the fact cards stretch to the figure's height.
        .fixedSize(horizontal: false, vertical: true)
    }
}

/// How to play the patient: the one-word stance, tag chips and the acting cues with their traits.
private struct ProfileTab: View {
    let patientCase: PatientCase

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text("Play as")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                Text(patientCase.playAs)
                    .font(.largeTitle.weight(.heavy))
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 20)
            .padding(.vertical, 18)
            .liveCard(cornerRadius: 26)
            .accessibilityElement(children: .combine)

            TagFlowLayout(spacing: 8) {
                ForEach(patientCase.profileTags, id: \.self) { tag in
                    Text(tag)
                        .font(.callout.weight(.semibold))
                        .padding(.horizontal, 14)
                        .padding(.vertical, 9)
                        .background(.fill.tertiary, in: .capsule)
                }
            }

            VStack(alignment: .leading, spacing: 8) {
                Text("How to Act")
                    .font(.footnote.weight(.semibold))
                    .foregroundStyle(.secondary)
                    .accessibilityAddTraits(.isHeader)
                ForEach(patientCase.howToAct.filter { $0.trait != nil }) { cue in
                    HStack(alignment: .firstTextBaseline, spacing: 10) {
                        Text(cue.behaviour)
                            .font(.callout.weight(.semibold))
                        Spacer(minLength: 0)
                        Text(cue.trait?.displayName ?? "")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    .accessibilityElement(children: .combine)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 18)
            .padding(.vertical, 12)
            .liveCard(cornerRadius: 24)
        }
    }
}

/// The screen's one strong element: an inverted card with the doctor's topic and the whispered answer keyword.
private struct CueCard: View {
    let cue: LiveCue?
    var isConnected = true

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @ScaledMetric(relativeTo: .largeTitle) private var keywordSize: CGFloat = 40

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Label(cue?.topic ?? "Cues", systemImage: "ear")
                .font(.subheadline.weight(.semibold))
                .opacity(0.7)
            Text(keyword)
                .font(.system(size: keywordSize, weight: .heavy))
                .lineLimit(3)
                .minimumScaleFactor(0.6)
        }
        .contentTransition(.opacity)
        .animation(reduceMotion ? nil : .smooth, value: cue)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 22)
        .padding(.top, 18)
        .padding(.bottom, 22)
        .foregroundStyle(Color(.systemBackground))
        .background(Color.primary, in: .rect(cornerRadius: 30))
        .dynamicTypeSize(...DynamicTypeSize.accessibility2)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.updatesFrequently)
        .onChange(of: cue) { _, newValue in
            // SwiftUI has no live-region modifier, so new cues are announced explicitly.
            guard let newValue else { return }
            AccessibilityNotification.Announcement("\(newValue.topic): \(newValue.keyword)").post()
        }
    }

    /// At most five words, so the cue can be read at a glance.
    private var keyword: String {
        guard let cue else { return isConnected ? "Listening…" : "Reconnecting…" }
        return cue.keyword.split(separator: " ").prefix(5).joined(separator: " ")
    }
}

/// Red live dot and the running session clock.
private struct ElapsedTimeLine: View {
    let seconds: Int

    @ScaledMetric(relativeTo: .largeTitle) private var timeSize: CGFloat = 34

    var body: some View {
        HStack(spacing: 10) {
            LiveDot()
            Text(ElapsedTime.format(seconds))
                .font(.system(size: timeSize, weight: .semibold))
                .monospacedDigit()
                .contentTransition(.numericText(value: Double(seconds)))
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Live, elapsed time")
        .accessibilityValue(Duration.seconds(seconds).formatted(.units(allowed: [.minutes, .seconds], width: .wide)))
    }
}

#Preview {
    NavigationStack {
        PatientLiveView()
    }
    .previewEnvironment(role: .patient, partner: .partner, elapsedSeconds: SampleData.previewLiveElapsedSeconds)
}
