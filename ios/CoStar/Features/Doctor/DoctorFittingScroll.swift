import SwiftUI

/// Lays content out to fill the screen, and scrolls only when large Dynamic Type sizes make it taller than the screen.
struct DoctorFittingScroll<Content: View>: View {
    @ViewBuilder var content: Content

    var body: some View {
        ViewThatFits(in: .vertical) {
            content
            ScrollView {
                content
            }
        }
    }
}
