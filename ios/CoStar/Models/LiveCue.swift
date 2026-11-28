import Foundation

/// A cue whispered to the patient student via AirPods: the doctor's topic and a short answer keyword (max 5 words).
struct LiveCue: Sendable, Hashable, Identifiable, Codable {
    let topic: String
    let keyword: String

    var id: String { topic }
}
