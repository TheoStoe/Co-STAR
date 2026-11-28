import SwiftUI

/// Small red dot that blinks while something is live or listening. Static when Reduce Motion is on.
struct LiveDot: View {
    var size: CGFloat = 8
    var period: TimeInterval = 1.6

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        TimelineView(.animation(paused: reduceMotion)) { context in
            Circle()
                .fill(.red)
                .frame(width: size, height: size)
                .opacity(reduceMotion ? 1 : opacity(at: context.date))
        }
        .accessibilityHidden(true)
    }

    /// Fades between 1 and 0.25, matching the design's blink keyframes.
    private func opacity(at date: Date) -> Double {
        let phase = date.timeIntervalSinceReferenceDate.truncatingRemainder(dividingBy: period) / period
        return 0.625 + 0.375 * cos(phase * 2 * .pi)
    }
}

#Preview {
    HStack {
        LiveDot()
        Text("Live")
    }
}
