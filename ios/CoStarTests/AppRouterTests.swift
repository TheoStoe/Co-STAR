import Testing
@testable import CoStar

@MainActor
struct AppRouterTests {
    let router = AppRouter()

    @Test func patientJourneyStartsAtRoleBrief() {
        router.startPatientJourney(with: SampleData.thomas)
        #expect(router.path == [.roleBrief])
        #expect(router.session?.role == .patient)
        #expect(router.session?.elapsedSeconds == 0)
    }

    @Test(arguments: [(PartnerKind.ai, Route.caseIntro), (PartnerKind.partner, Route.joinScan)])
    func doctorJourneyStartDependsOnPartner(partner: PartnerKind, first: Route) {
        router.startDoctorJourney(partner: partner, with: SampleData.thomas)
        #expect(router.path == [first])
        #expect(router.session?.role == .doctor)
        #expect(router.session?.partner == partner)
    }

    @Test func practiseAgainReplacesPathWithCaseIntro() {
        router.startPatientJourney(with: SampleData.thomas)
        router.push(.pairShowCode)
        router.push(.feedback("x"))
        let previous = router.session
        router.practiseAgain(with: SampleData.thomas)
        #expect(router.path == [.caseIntro])
        // Ids come from the backend now, so a fresh journey is a new session object without an id yet.
        #expect(router.session !== previous)
        #expect(router.session?.id == nil)
    }

    @Test func popToRootClearsPath() {
        router.replace(with: [.caseIntro, .doctorLive, .debrief])
        router.pop()
        #expect(router.path == [.caseIntro, .doctorLive])
        router.popToRoot()
        #expect(router.path.isEmpty)
    }

    @Test func onlyLiveDebriefAndFeedbackHideBackButton() {
        let hidden: [Route] = [.patientLive, .doctorLive, .debrief, .feedback("x")]
        let shown: [Route] = [.roleBrief, .pairShowCode, .joinScan, .caseIntro]
        #expect(hidden.map(\.hidesBackButton) == [true, true, true, true])
        #expect(shown.map(\.hidesBackButton) == [false, false, false, false])
    }
}
