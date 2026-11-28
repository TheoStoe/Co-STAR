import Foundation

/// A practice case: everything both students see about the patient. Strings are display-ready, quotes included.
struct PatientCase: Sendable, Hashable, Identifiable, Codable {
    let id: String
    let name: String
    let age: Int
    let initials: String
    /// Shown as "History taking" on the doctor's case intro.
    let caseType: String
    let lengthMinutes: Int
    let chiefComplaint: String
    /// Short lines under the complaint on the patient's role brief.
    let keyFacts: [String]
    /// The one-word acting instruction ("Downplays").
    let playAs: String
    let background: [CaseFact]
    let howToAct: [ActingCue]
    /// What the patient says first; the doctor only sees this.
    let reasonForVisit: String
    let painFacts: [CaseFact]
    /// Accessibility description of the pain marker on the body diagram.
    let painLocation: String
    let profileTags: [String]
    let liveCues: [LiveCue]
    /// Relative to the backend origin, so it also works on a physical iPhone.
    var portraitPath: String? = nil
    var painSpot: PainSpot? = nil

    /// "Thomas, 58"
    var title: String { "\(name), \(age)" }
}

/// A labelled value, e.g. "Why now" → "Wife made you come" or "Pain" → "7/10".
struct CaseFact: Sendable, Hashable, Identifiable, Codable {
    let label: String
    let value: String

    var id: String { label }
}

/// One "how to act" instruction, optionally tied to a Big Five trait.
struct ActingCue: Sendable, Hashable, Identifiable, Codable {
    let behaviour: String
    let trait: BigFiveTrait?
    let level: TraitLevel?
    /// The trait is present but the patient hides it (design: "Neuroticism · hidden").
    let isHidden: Bool

    var id: String { behaviour }

    init(behaviour: String, trait: BigFiveTrait? = nil, level: TraitLevel? = nil, isHidden: Bool = false) {
        self.behaviour = behaviour
        self.trait = trait
        self.level = level
        self.isHidden = isHidden
    }
}

enum BigFiveTrait: String, Sendable, Hashable, CaseIterable, Codable {
    case openness
    case conscientiousness
    case extraversion
    case agreeableness
    case neuroticism

    var displayName: String { rawValue.capitalized }
}

enum TraitLevel: String, Sendable, Hashable, CaseIterable, Codable {
    case low
    case medium
    case high

    var displayName: String { rawValue.capitalized }

    /// Position on a 1–5 scale, as used in the design's trait bars.
    var rating: Int {
        switch self {
        case .low: 2
        case .medium: 3
        case .high: 4
        }
    }
}

struct PainSpot: Sendable, Hashable, Codable {
    let x: Double
    let y: Double
}
