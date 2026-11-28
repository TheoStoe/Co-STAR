import Foundation

/// The part the student plays in a practice session.
enum Role: String, Sendable, Hashable, CaseIterable, Codable {
    case patient
    case doctor

    var displayName: String {
        switch self {
        case .patient: "Patient"
        case .doctor: "Doctor"
        }
    }
}

/// Who plays the patient when the student is the doctor.
enum PartnerKind: String, Sendable, Hashable, CaseIterable, Codable {
    case ai
    case partner

    var displayName: String {
        switch self {
        case .ai: "AI patient"
        case .partner: "Partner · scan code"
        }
    }
}
