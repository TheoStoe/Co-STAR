import Foundation

/// Data for the Overview screen (session rows come separately from `CoStarService.sessions()`).
struct Overview: Sendable, Hashable, Codable {
    let lastScore: Int
    let maxScore: Int
    let streakDays: Int
    let periods: [ScorePeriod]
    /// One entry per day, oldest first, ending today.
    let dailyPractice: [DailyPractice]

    func period(_ kind: PeriodKind) -> ScorePeriod? {
        periods.first { $0.kind == kind }
    }
}

enum PeriodKind: String, Sendable, Hashable, CaseIterable, Identifiable, Codable {
    case twoWeeks
    case sixMonths

    var id: Self { self }

    var displayName: String {
        switch self {
        case .twoWeeks: "2 weeks"
        case .sixMonths: "6 months"
        }
    }
}

/// Score change per category over a period; the deltas sum to the badge next to the last score.
struct ScorePeriod: Sendable, Hashable, Identifiable, Codable {
    let kind: PeriodKind
    let deltas: [CategoryDelta]

    var id: PeriodKind { kind }

    var totalDelta: Int {
        deltas.reduce(0) { $0 + $1.change }
    }
}

struct CategoryDelta: Sendable, Hashable, Identifiable, Codable {
    let category: ScoreCategory
    let from: Int
    let to: Int
    let max: Int

    var id: ScoreCategory { category }
    var change: Int { to - from }
}

struct DailyPractice: Sendable, Hashable, Identifiable, Codable {
    let date: Date
    let sessions: Int

    var id: Date { date }
}
