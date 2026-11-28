import Foundation

/// The five scored categories: history (AMBOSS checklist) plus four communication ratings (OSCE global rating).
enum ScoreCategory: String, Sendable, Hashable, CaseIterable, Identifiable, Codable {
    case history
    case empathy
    case structure
    case verbal
    case nonVerbal

    var id: Self { self }

    var displayName: String {
        switch self {
        case .history: "History"
        case .empathy: "Empathy"
        case .structure: "Structure"
        case .verbal: "Verbal"
        case .nonVerbal: "Non-verbal"
        }
    }

    var maxScore: Int {
        self == .history ? 10 : 5
    }

    static let communication: [ScoreCategory] = [.empathy, .structure, .verbal, .nonVerbal]

    /// 30 points: history 10 + four communication categories of 5.
    static var totalMaxScore: Int {
        allCases.reduce(0) { $0 + $1.maxScore }
    }
}
