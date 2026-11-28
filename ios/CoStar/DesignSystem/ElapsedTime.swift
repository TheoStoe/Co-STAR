import Foundation

enum ElapsedTime {
    /// "03:15" for 195 seconds. Minutes keep counting past 59 because a session never reaches an hour.
    static func format(_ seconds: Int) -> String {
        let clamped = max(0, seconds)
        return String(format: "%02d:%02d", clamped / 60, clamped % 60)
    }
}
