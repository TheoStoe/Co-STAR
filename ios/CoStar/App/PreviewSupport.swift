#if DEBUG
import SwiftUI

extension View {
    /// Injects the router, a practice session on the sample case and the sample service, as RootView would.
    /// Without a `sessionID` the session is not created yet, as on the pairing screens.
    func previewEnvironment(role: Role = .doctor, partner: PartnerKind = .ai, sessionID: SessionID? = nil, elapsedSeconds: Int = 0) -> some View {
        environment(AppRouter())
            .environment(PracticeSession(id: sessionID, role: role, partner: partner, patientCase: SampleData.thomas, elapsedSeconds: elapsedSeconds))
            .environment(\.coStarService, SampleCoStarService())
    }
}
#endif
