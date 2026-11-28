import Foundation

/// The 6-digit code (also encoded in the QR code) the doctor uses to join the patient's session.
struct PairingCode: Sendable, Hashable {
    let digits: String

    /// "482 913"
    var formatted: String {
        guard digits.count == 6 else { return digits }
        return "\(digits.prefix(3)) \(digits.suffix(3))"
    }

    /// What the QR code on the patient's phone contains.
    var qrContent: String { "costar://join?code=\(digits)" }

    /// Reads a scanned QR code (`qrContent`) or six typed digits; nil for anything else.
    init?(scanned text: String) {
        let trimmed = text.trimmingCharacters(in: .whitespaces)
        let candidate = URLComponents(string: trimmed)?.queryItems?.first { $0.name == "code" }?.value ?? trimmed
        guard candidate.count == 6, candidate.allSatisfy(\.isASCII), candidate.allSatisfy(\.isNumber) else { return nil }
        digits = candidate
    }

    init(digits: String) {
        self.digits = digits
    }
}

enum PairingStatus: Sendable, Hashable {
    /// Patient: "Waiting for doctor". Doctor: "Looking for code".
    case waiting
    /// Patient: "Doctor joined". Doctor: "Connected to <name>".
    case joined
}
