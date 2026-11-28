import Foundation
import Testing
@testable import CoStar

struct OverviewTests {
    @Test(arguments: [(PeriodKind.twoWeeks, 5), (PeriodKind.sixMonths, 7)])
    func periodDeltasSumToBadge(kind: PeriodKind, expected: Int) throws {
        let period = try #require(SampleData.overview.period(kind))
        #expect(period.totalDelta == expected)
    }

    @Test func everyPeriodCoversEveryCategoryWithinBounds() {
        for period in SampleData.overview.periods {
            #expect(period.deltas.map(\.category) == ScoreCategory.allCases)
            for delta in period.deltas {
                #expect(delta.max == delta.category.maxScore)
                #expect((0...delta.max).contains(delta.from))
                #expect((0...delta.max).contains(delta.to))
            }
        }
    }

    @Test func periodsEndAtLastFeedbackScores() {
        let feedback = SampleData.thomasFeedback
        for period in SampleData.overview.periods {
            for delta in period.deltas {
                let current = delta.category == .history
                    ? feedback.historyScore
                    : feedback.communication.first { $0.category == delta.category }?.score
                #expect(delta.to == current)
            }
        }
    }

    @Test func dailyPracticeSpansJun8ToNov28() throws {
        let days = SampleData.overview.dailyPractice
        let calendar = Calendar(identifier: .gregorian)
        #expect(days.count == 174)
        let first = try #require(days.first)
        let last = try #require(days.last)
        #expect(calendar.dateComponents([.month, .day], from: first.date) == DateComponents(month: 6, day: 8))
        #expect(calendar.dateComponents([.month, .day], from: last.date) == DateComponents(month: 11, day: 28))
        #expect(calendar.component(.weekday, from: first.date) == 2) // Monday
        #expect(days.reduce(0) { $0 + $1.sessions } == 140)
    }

    @Test func streakMatchesTrailingPracticeDays() {
        let trailing = SampleData.overview.dailyPractice.reversed().prefix { $0.sessions > 0 }.count
        #expect(trailing == SampleData.overview.streakDays)
        #expect(SampleData.overview.streakDays == 6)
    }
}
