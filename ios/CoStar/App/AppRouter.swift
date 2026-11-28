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
    var path: [Route] = [] {
        // Back at the Overview, the journey is over (also after Back from the first screen).
        didSet { if path.isEmpty { session?.disconnect() } }
    }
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
        start(PracticeSession(role: .patient, partner: .partner, patientCase: patientCase), at: [.roleBrief])
    }

    /// Overview "Doctor" sheet: AI patient goes straight to the case, a partner is joined by scanning first.
    func startDoctorJourney(partner: PartnerKind, with patientCase: PatientCase) {
        start(PracticeSession(role: .doctor, partner: partner, patientCase: patientCase), at: partner == .ai ? [.caseIntro] : [.joinScan])
    }

    /// Feedback "Practise again": a fresh doctor session with the AI patient, starting at the case intro.
    func practiseAgain(with patientCase: PatientCase) {
        startDoctorJourney(partner: .ai, with: patientCase)
    }

    /// Moves this phone to where the session's phase says, whether this phone or the other one changed it.
    func follow(_ phase: SessionPhase) {
        if let route = Self.route(after: phase, path: path, sessionID: session?.id) {
            push(route)
        }
        if phase == .finished {
            session?.disconnect()
        }
    }

    /// The screen to push for a phase, or nil if this phone is already there.
    static func route(after phase: SessionPhase, path: [Route], sessionID: SessionID?) -> Route? {
        switch phase {
        case .waiting, .live:
            return nil
        case .debrief:
            let isPastLive = path.contains { route in
                if case .feedback = route { return true }
                return route == .debrief
            }
            return isPastLive ? nil : .debrief
        case .finished:
            guard let sessionID, !path.contains(.feedback(sessionID)) else { return nil }
            return .feedback(sessionID)
        }
    }

    private func start(_ newSession: PracticeSession, at routes: [Route]) {
        session?.disconnect()
        session = newSession
        replace(with: routes)
    }
}
