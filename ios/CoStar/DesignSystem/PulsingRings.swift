import SwiftUI

/// Rings that grow out of a circular view and fade, signalling someone is speaking or the app is listening.
/// Place it behind the circle at the same size. Draws nothing when Reduce Motion is on.
struct PulsingRings: View {
    var ringCount: Int = 2
    var period: TimeInterval = 2.2
    var maxScale: CGFloat = 1.45
    var lineWidth: CGFloat = 1.5
    var color: Color = .primary

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        if !reduceMotion {
            TimelineView(.animation) { context in
                ZStack {
                    ForEach(0..<ringCount, id: \.self) { index in
                        let progress = progress(at: context.date, ring: index)
                        Circle()
                            .stroke(color, lineWidth: lineWidth)
                            .scaleEffect(1 + (maxScale - 1) * progress)
                            .opacity(0.16 * (1 - progress))
                    }
                }
            }
            .accessibilityHidden(true)
        }
    }

    /// 0…1 through one ring's cycle; rings are evenly staggered.
    private func progress(at date: Date, ring: Int) -> CGFloat {
        let offset = period * Double(ring) / Double(max(ringCount, 1))
        let time = date.timeIntervalSinceReferenceDate + offset
        return CGFloat(time.truncatingRemainder(dividingBy: period) / period)
    }
}

#Preview {
    ZStack {
        PulsingRings()
        Circle()
            .fill(.quaternary)
        Text("TB")
            .font(.largeTitle)
    }
    .frame(width: 168, height: 168)
}
