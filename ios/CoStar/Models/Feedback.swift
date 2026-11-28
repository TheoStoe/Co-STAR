import Foundation

/// Scored feedback for one session. Strings are display-ready, quotes included.
struct Feedback: Sendable, Hashable, Codable {
    let sessionID: SessionID
    /// The case of this session, for the patient card at the top.
    let patientCase: PatientCase
    let checklist: [ChecklistItem]
    let communication: [CommunicationRating]
    let summary: String
    let strength: String
    let nextTime: String
    /// Total points compared with the previous session ("+2 since last").
    let changeSinceLast: Int
    let sources: [ScoringSource]
    /// The role-play, turn by turn.
    let transcript: [TranscriptTurn]

    var historyScore: Int { Scoring.historyScore(for: checklist) }
    var communicationScore: Int { communication.reduce(0) { $0 + $1.score } }
    var totalScore: Int { historyScore + communicationScore }
    var maxScore: Int { ScoreCategory.totalMaxScore }

    var askedItems: [ChecklistItem] { checklist.filter { $0.status == .ok } }
    /// Missed and skipped items, which carry a tip.
    var gaps: [ChecklistItem] { checklist.filter { $0.status != .ok } }
}

enum Scoring {
    /// round(asked / items not skipped × 10); skipping is fair and does not cost points.
    static func historyScore(for checklist: [ChecklistItem]) -> Int {
        let due = checklist.filter { $0.status != .skipped }.count
        guard due > 0 else { return 0 }
        let asked = checklist.filter { $0.status == .ok }.count
        let maxScore = Double(ScoreCategory.history.maxScore)
        return Int((Double(asked) / Double(due) * maxScore).rounded())
    }
}

/// One AMBOSS history checklist item adapted to the case.
struct ChecklistItem: Sendable, Hashable, Identifiable, Codable {
    let name: String
    let status: ChecklistStatus
    /// What the patient said, e.g. "“A few times a week”".
    let finding: String?
    /// The student's own reason, from the reflection chat.
    let studentAnswer: String?
    let tip: String?

    var id: String { name }

    init(_ name: String, _ status: ChecklistStatus, finding: String? = nil, studentAnswer: String? = nil, tip: String? = nil) {
        self.name = name
        self.status = status
        self.finding = finding
        self.studentAnswer = studentAnswer
        self.tip = tip
    }
}

enum ChecklistStatus: String, Sendable, Hashable, CaseIterable, Codable {
    case ok
    case missed
    /// Skipped for a fair reason; excluded from the history score.
    case skipped

    var accessibilityLabel: String {
        switch self {
        case .ok: "Asked"
        case .missed: "Missed"
        case .skipped: "Skipped, fine"
        }
    }
}

struct CommunicationRating: Sendable, Hashable, Identifiable, Codable {
    let category: ScoreCategory
    let score: Int
    let good: String
    let bad: String
    let quote: String?

    var id: ScoreCategory { category }
}

/// "Based on" entry in the scoring info popover.
struct ScoringSource: Sendable, Hashable, Identifiable, Codable {
    let area: String
    let basis: String

    var id: String { area }
}

/// One spoken turn of the role-play.
struct TranscriptTurn: Sendable, Hashable, Identifiable, Codable {
    let id: Int
    let speaker: Role
    /// Seconds since the role-play started.
    let seconds: Int
    let text: String
}
