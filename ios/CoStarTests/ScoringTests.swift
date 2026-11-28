import Testing
@testable import CoStar

struct ScoringTests {
    @Test func sampleFeedbackScoresMatchDesign() {
        let feedback = SampleData.thomasFeedback
        #expect(feedback.askedItems.count == 11)
        #expect(feedback.checklist.filter { $0.status != .skipped }.count == 15)
        #expect(feedback.historyScore == 7)
        #expect(feedback.communicationScore == 14)
        #expect(feedback.totalScore == 21)
        #expect(feedback.maxScore == 30)
    }

    @Test func totalMatchesLastScoreOnOverview() {
        #expect(SampleData.thomasFeedback.totalScore == SampleData.overview.lastScore)
        #expect(SampleData.sessions.first?.points == SampleData.thomasFeedback.totalScore)
    }

    @Test func skippedItemsDoNotCount() {
        let checklist = [
            ChecklistItem("A", .ok),
            ChecklistItem("B", .skipped),
            ChecklistItem("C", .skipped),
        ]
        #expect(Scoring.historyScore(for: checklist) == 10)
    }

    @Test func historyScoreRoundsToNearest() {
        let twoOfThree = [ChecklistItem("A", .ok), ChecklistItem("B", .ok), ChecklistItem("C", .missed)]
        #expect(Scoring.historyScore(for: twoOfThree) == 7)
        let oneOfFour = [ChecklistItem("A", .ok), ChecklistItem("B", .missed), ChecklistItem("C", .missed), ChecklistItem("D", .missed)]
        #expect(Scoring.historyScore(for: oneOfFour) == 3)
    }

    @Test func emptyOrAllSkippedChecklistScoresZero() {
        #expect(Scoring.historyScore(for: []) == 0)
        #expect(Scoring.historyScore(for: [ChecklistItem("A", .skipped)]) == 0)
    }
}
