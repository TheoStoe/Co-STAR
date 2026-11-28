import Foundation

/// An open question for the shared debrief; the backend ticks it off once the conversation covers it (tap = manual).
struct DebriefTopic: Sendable, Hashable, Identifiable {
    let id: String
    let name: String
    let category: ScoreCategory
    var isDone: Bool
}
