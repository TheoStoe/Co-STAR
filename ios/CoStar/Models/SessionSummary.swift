import Foundation

typealias SessionID = String

/// A past session row on the Overview.
struct SessionSummary: Sendable, Hashable, Identifiable, Codable {
    let id: SessionID
    let patientName: String
    let patientAge: Int
    /// Relative to the backend origin; nil for demo patients without a painting.
    var portraitPath: String? = nil
    let role: Role
    let subtitle: String
    /// The subtitle is a finding about the partner rather than the complaint, so it is shown in primary colour.
    let isSubtitleHighlighted: Bool
    let points: Int
    /// Display-ready, e.g. "Today", "Partner · Tue", "Nov 20".
    let dateLabel: String

    /// "Thomas, 58"
    var title: String { "\(patientName), \(patientAge)" }

    /// Fallback when there is no painting: "Thomas" → "T".
    var initials: String { String(patientName.prefix(1)) }
}
