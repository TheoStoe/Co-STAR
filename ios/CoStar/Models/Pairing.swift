import Foundation

/// The 6-digit code (also encoded in the QR code) the doctor uses to join the patient's session.
struct PairingCode: Sendable, Hashable {
    let digits: String

    /// "482 913"
    var formatted: String {
        guard digits.count == 6 else { return digits }
        return "\(digits.prefix(3)) \(digits.suffix(3))"
    }
}

enum PairingStatus: Sendable, Hashable {
    /// Patient: "Waiting for doctor". Doctor: "Looking for code".
    case waiting
    /// Patient: "Doctor joined". Doctor: "Connected to <name>".
    case joined
}
