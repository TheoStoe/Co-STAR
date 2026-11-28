// Owned by: Debrief agent. Inputs: none (AppRouter, PracticeSession and coStarService from the environment). Back button hidden by RootView.
import SwiftUI

struct DebriefView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session
    @Environment(\.coStarService) private var service

    @State private var topics: [DebriefTopic] = []

    var body: some View {
        ScrollView {
            VStack(spacing: 28) {
                DebriefRoleBadges()
                topicSection
            }
            // One centred column on iPad; a no-op at iPhone widths.
            .readableWidth()
            .padding(.horizontal)
            .padding(.top, 8)
        }
        .scrollBounceBehavior(.basedOnSize)
        // The mic is the screen's main control, so it sits in a bar that registers with the scroll edge effect.
        .safeAreaBar(edge: .bottom) {
            // Only the recording phone records; the other phone's control just shows that it is listening.
            DebriefListeningControl(isListening: isListening, isInteractive: isRecordingPhone)
                .padding(.bottom, 8)
        }
        .navigationTitle("Debrief Together")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button("Done", role: .confirm) {
                    session.live?.endDebrief()
                    router.follow(.finished)
                }
                // `.confirm` alone is not guaranteed to render prominent (hig-notes §3).
                .primaryActionStyle()
            }
        }
        .task {
            guard let id = session.id else { return }
            topics = (try? await service.debriefTopics(for: id)) ?? []
        }
        .onAppear {
            if isRecordingPhone { session.live?.isMicrophoneOn = true }
        }
    }

    private var isRecordingPhone: Bool { session.live?.isRecordingPhone ?? true }

    /// Recording phone: whether the microphone is sent. Other phone: always shown as listening, since the recording phone listens.
    private var isListening: Binding<Bool> {
        Binding(get: { !isRecordingPhone || session.live?.isMicrophoneOn ?? true },
                set: { session.live?.isMicrophoneOn = $0 })
    }

    /// Ticks from either phone or the backend's listener win over the loaded state.
    private func isDone(_ topic: Binding<DebriefTopic>) -> Binding<Bool> {
        Binding(get: { session.live?.topicStates[topic.wrappedValue.id] ?? topic.wrappedValue.isDone },
                set: { isDone in
                    topic.wrappedValue.isDone = isDone
                    session.live?.setTopic(topic.wrappedValue.id, isDone: isDone)
                })
    }

    private var topicSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Talk About")
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.secondary)
                .padding(.horizontal, 4)
                .accessibilityAddTraits(.isHeader)
            ForEach($topics) { $topic in
                let done = isDone($topic)
                Toggle(isOn: done) {
                    DebriefTopicLabel(topic: DebriefTopic(id: topic.id, name: topic.name, category: topic.category, isDone: done.wrappedValue))
                }
                .toggleStyle(DebriefTopicToggleStyle())
            }
        }
    }
}

#Preview {
    NavigationStack {
        DebriefView()
    }
    .previewEnvironment(sessionID: SampleData.latestSessionID)
}
