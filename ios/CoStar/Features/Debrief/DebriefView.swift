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
            .padding(.horizontal)
            .padding(.top, 8)
        }
        .scrollBounceBehavior(.basedOnSize)
        // The mic is the screen's main control, so it sits in a bar that registers with the scroll edge effect.
        .safeAreaBar(edge: .bottom) {
            DebriefListeningControl()
                .padding(.bottom, 8)
        }
        .navigationTitle("Debrief Together")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button("Done", role: .confirm) {
                    router.push(.feedback(session.id))
                }
                // `.confirm` alone is not guaranteed to render prominent (hig-notes §3).
                .primaryActionStyle()
            }
        }
        .task {
            topics = (try? await service.debriefTopics(for: session.id)) ?? []
        }
    }

    private var topicSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Talk About")
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.secondary)
                .padding(.horizontal, 4)
                .accessibilityAddTraits(.isHeader)
            ForEach($topics) { $topic in
                Toggle(isOn: $topic.isDone) {
                    DebriefTopicLabel(topic: topic)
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
    .previewEnvironment()
}
