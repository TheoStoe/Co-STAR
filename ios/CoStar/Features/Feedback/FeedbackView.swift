// Owned by: Feedback agent. Inputs: sessionID (AppRouter and coStarService from the environment). Reached from Debrief or an Overview session row, so it must not require a PracticeSession.
import SwiftUI

struct FeedbackView: View {
    let sessionID: SessionID

    @Environment(AppRouter.self) private var router
    @Environment(\.coStarService) private var service

    @State private var state: LoadState = .loading
    @State private var expanded: ScoreCategory?
    @State private var showsScoringInfo = false
    @State private var showsTranscript = false
    @State private var isStartingPractice = false

    private enum LoadState {
        case loading
        case loaded(Feedback)
        case missing
        case failed
    }

    var body: some View {
        content
            .navigationTitle("Feedback")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { toolbarContent }
            .safeAreaBar(edge: .bottom) { practiseAgainBar }
            .sheet(isPresented: $showsScoringInfo) {
                if case .loaded(let feedback) = state {
                    FeedbackScoringInfoSheet(sources: feedback.sources)
                }
            }
            .sheet(isPresented: $showsTranscript) {
                if case .loaded(let feedback) = state {
                    FeedbackTranscriptSheet(patientCase: feedback.patientCase, transcript: feedback.transcript)
                }
            }
            .task(id: sessionID) { await load() }
    }

    @ViewBuilder
    private var content: some View {
        switch state {
        case .loading:
            ProgressView()
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        case .loaded(let feedback):
            List {
                FeedbackPatientCard(patientCase: feedback.patientCase) {
                    showsTranscript = true
                }
                .listRowSeparator(.hidden)
                FeedbackSummaryCards(feedback: feedback)
                    .padding(.bottom, 10)
                    .listRowSeparator(.hidden)
                ForEach(ScoreCategory.allCases) { category in
                    FeedbackCategoryRow(category: category, feedback: feedback, isExpanded: expansion(for: category))
                        .listRowSeparator(.hidden)
                }
            }
            // White page: glass summary cards, categories are separator-free rows.
            .listStyle(.plain)
            // Room between the last category and the Practise Again bar.
            .contentMargins(.bottom, 32, for: .scrollContent)
        case .missing:
            ContentUnavailableView("No Feedback", systemImage: "doc.text.magnifyingglass",
                                   description: Text("This session has no scored feedback."))
        case .failed:
            ContentUnavailableView("Feedback Unavailable", systemImage: "exclamationmark.triangle",
                                   description: Text("The feedback could not be loaded. Try again later."))
        }
    }

    @ToolbarContentBuilder
    private var toolbarContent: some ToolbarContent {
        ToolbarItem(placement: .cancellationAction) {
            Button(role: .close) {
                router.popToRoot()
            }
        }
        if case .loaded(let feedback) = state {
            ToolbarItemGroup(placement: .topBarTrailing) {
                Button("How This Is Scored", systemImage: "info.circle") {
                    showsScoringInfo = true
                }
                ShareLink(item: shareText(for: feedback))
            }
        }
    }

    private var practiseAgainBar: some View {
        Button {
            Task { await practiseAgain() }
        } label: {
            Text("Practise Again")
                .frame(maxWidth: .infinity)
        }
        .primaryActionStyle()
        .buttonBorderShape(.capsule)
        .controlSize(.large)
        .disabled(isStartingPractice)
        .padding(.horizontal)
        .padding(.bottom, 8)
    }

    /// One category open at a time.
    private func expansion(for category: ScoreCategory) -> Binding<Bool> {
        Binding(
            get: { expanded == category },
            set: { expanded = $0 ? category : nil }
        )
    }

    private func load() async {
        do {
            state = .loaded(try await service.feedback(for: sessionID))
        } catch CoStarServiceError.notFound {
            state = .missing
        } catch {
            state = .failed
        }
    }

    /// Feedback carries no case reference, so the service picks the case to practise next.
    private func practiseAgain() async {
        isStartingPractice = true
        defer { isStartingPractice = false }
        guard let patientCase = try? await service.practiceCase() else { return }
        router.practiseAgain(with: patientCase)
    }

    private func shareText(for feedback: Feedback) -> String {
        var text = "Co-Star: \(feedback.totalScore) of \(feedback.maxScore) points"
        if feedback.changeSinceLast != 0 {
            text += " (\(feedback.changeSinceLast.formatted(.number.sign(strategy: .always()))) since last)"
        }
        return text + ". Strength: \(feedback.strength). Next time: \(feedback.nextTime)."
    }
}

#Preview("Feedback") {
    NavigationStack {
        FeedbackView(sessionID: SampleData.latestSessionID)
    }
    .previewEnvironment()
}

#Preview("No Feedback") {
    NavigationStack {
        FeedbackView(sessionID: "unknown-session")
    }
    .previewEnvironment()
}
