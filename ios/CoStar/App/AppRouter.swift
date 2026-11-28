import Observation

/// Every pushed screen. Overview is the stack's root and has no route.
enum Route: Hashable {
    // Patient journey
    case roleBrief
    case pairShowCode
    case patientLive
    // Doctor journey
    case joinScan
    case caseIntro
    case doctorLive
    // Overview "See All"; on the path so its session rows can push feedback on top.
    case allSessions
    // Shared end of both journeys
    case debrief
    case feedback(SessionID)

    /// Live and debrief screens are left only via End / Done; feedback only via its Close button, which returns to the Overview.
    var hidesBackButton: Bool {
        switch self {
        case .patientLive, .doctorLive, .debrief, .feedback: true
        default: false
        }
    }
}

@Observable @MainActor
final class AppRouter {
    var path: [Route] = []
    /// The journey in progress; nil until the first journey starts.
    private(set) var session: PracticeSession?

    func push(_ route: Route) {
        path.append(route)
    }

    func pop() {
        guard !path.isEmpty else { return }
        path.removeLast()
    }

    func popToRoot() {
        path.removeAll()
    }

    func replace(with routes: [Route]) {
        path = routes
    }

    /// Overview "Patient": role brief → show code → live → debrief → feedback.
    func startPatientJourney(with patientCase: PatientCase) {
        session = PracticeSession(role: .patient, partner: .partner, patientCase: patientCase)
        replace(with: [.roleBrief])
    }

    /// Overview "Doctor" sheet: AI patient goes straight to the case, a partner is joined by scanning first.
    func startDoctorJourney(partner: PartnerKind, with patientCase: PatientCase) {
        session = PracticeSession(role: .doctor, partner: partner, patientCase: patientCase)
        replace(with: partner == .ai ? [.caseIntro] : [.joinScan])
    }

    /// Feedback "Practise again": a fresh doctor session with the AI patient, starting at the case intro.
    func practiseAgain(with patientCase: PatientCase) {
        startDoctorJourney(partner: .ai, with: patientCase)
    }
}
