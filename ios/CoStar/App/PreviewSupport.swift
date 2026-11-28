#if DEBUG
import SwiftUI

extension View {
    /// Injects the router, a practice session on the sample case and the sample service, as RootView would.
    func previewEnvironment(role: Role = .doctor, partner: PartnerKind = .ai, elapsedSeconds: Int = 0) -> some View {
        environment(AppRouter())
            .environment(PracticeSession(role: role, partner: partner, patientCase: SampleData.thomas, elapsedSeconds: elapsedSeconds))
            .environment(\.coStarService, SampleCoStarService())
    }
}
#endif
