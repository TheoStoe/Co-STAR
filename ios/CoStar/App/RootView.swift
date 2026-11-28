import SwiftUI

/// The single navigation stack. Screens navigate through `AppRouter` from the environment.
struct RootView: View {
    @State private var router = AppRouter()

    var body: some View {
        NavigationStack(path: $router.path) {
            OverviewView()
                .navigationDestination(for: Route.self) { route in
                    destination(for: route)
                        .navigationBarBackButtonHidden(route.hidesBackButton)
                }
        }
        .environment(router)
        .environment(router.session)
        // Server phase changes move both phones: End or Done on the other phone lands here too.
        .onChange(of: router.session?.live?.phase) { _, phase in
            if let phase { router.follow(phase) }
        }
    }

    @ViewBuilder
    private func destination(for route: Route) -> some View {
        switch route {
        case .roleBrief: RoleBriefView()
        case .pairShowCode: PairShowCodeView()
        case .patientLive: PatientLiveView()
        case .joinScan: JoinScanView()
        case .caseIntro: CaseIntroView()
        case .doctorLive: DoctorLiveView()
        case .debrief: DebriefView()
        case .allSessions: OverviewAllSessionsView()
        case .feedback(let sessionID): FeedbackView(sessionID: sessionID)
        }
    }
}

#Preview {
    RootView()
}
