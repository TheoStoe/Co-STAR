import SwiftUI

@main
struct CoStarApp: App {
    private let service = RemoteCoStarService()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(\.coStarService, service)
        }
    }
}
