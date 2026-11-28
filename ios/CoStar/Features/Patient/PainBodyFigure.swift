import SwiftUI

/// Front body outline with a red pain spot, drawn in the design's 200 x 500 viewBox and scaled to fit.
struct PainBodyFigure: View {
    /// Pain spot centre and radius in viewBox units (centre of the chest).
    var spot = CGPoint(x: 100, y: 138)
    var spotRadius: CGFloat = 36
    var showsSpot = true
    /// True while the doctor's question about the location is the cue: the spot blinks to draw the eye.
    var isSpotBlinking = false
    let accessibilityDescription: String

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var isBlinkOn = true

    var body: some View {
        GeometryReader { proxy in
            let scale = proxy.size.width / BodyOutline.viewBox.width
            ZStack(alignment: .topLeading) {
                BodyOutline()
                    // systemGray3/2 stay visible on the grouped card in both modes; Gray6/5 nearly vanished in light mode.
                    .fill(LinearGradient(colors: [Color(.systemGray3), Color(.systemGray2)], startPoint: .top, endPoint: .bottom))

                Group {
                    PainHeat(radius: spotRadius * scale)
                        .position(x: spot.x * scale, y: spot.y * scale)
                        .frame(width: proxy.size.width, height: proxy.size.height)
                        .clipShape(BodyOutline())

                    Circle()
                        .fill(.red)
                        .stroke(Color(.systemBackground), lineWidth: 2 * scale)
                        .frame(width: 9 * scale, height: 9 * scale)
                        .position(x: spot.x * scale, y: spot.y * scale)
                }
                .opacity(showsSpot ? (isBlinkOn ? 1 : 0.15) : 0)
                .scaleEffect(isSpotBlinking && isBlinkOn ? 1.35 : 1, anchor: UnitPoint(x: spot.x / BodyOutline.viewBox.width, y: spot.y / BodyOutline.viewBox.height))
            }
        }
        .task(id: isSpotBlinking) {
            // Blinks until the next cue arrives; Reduce Motion keeps the spot still.
            guard isSpotBlinking, !reduceMotion else {
                withAnimation(.easeOut(duration: 0.2)) { isBlinkOn = true }
                return
            }
            while !Task.isCancelled {
                withAnimation(.easeInOut(duration: 0.35)) { isBlinkOn.toggle() }
                try? await Task.sleep(for: .seconds(0.45))
            }
            isBlinkOn = true
        }
        .aspectRatio(BodyOutline.viewBox.width / BodyOutline.viewBox.height, contentMode: .fit)
        .accessibilityElement()
        .accessibilityLabel(accessibilityDescription)
        .accessibilityAddTraits(.isImage)
    }
}

/// Soft red radial glow; it stays still, the figure makes it blink on a location cue.
private struct PainHeat: View {
    let radius: CGFloat

    var body: some View {
        Circle()
            .fill(RadialGradient(stops: [
                .init(color: .red.opacity(0.9), location: 0),
                .init(color: .red.opacity(0.35), location: 0.45),
                .init(color: .red.opacity(0), location: 1),
            ], center: .center, startRadius: 0, endRadius: radius))
            .frame(width: radius * 2, height: radius * 2)
    }
}

/// The body silhouette from p-live.dc.html, parsed from its SVG path (absolute M, L, C and Z only).
struct BodyOutline: Shape {
    static let viewBox = CGSize(width: 200, height: 500)

    private static let svgPath = """
    M100 11 C112 11 122 22 122 38 C122 52 115 63 108 66 L109 80 C118 86 138 90 150 96 C160 101 164 112 164 124 \
    C165 150 168 178 168 200 C169 225 172 250 172 266 C174 280 173 296 166 302 C160 306 155 300 155 290 \
    C155 276 154 250 152 228 C150 200 148 165 140 140 C140 168 132 190 131 210 C131 228 140 240 141 258 \
    C142 304 136 344 132 380 C134 412 130 452 124 476 C127 484 131 490 128 493 L108 493 C106 485 107 476 108 467 \
    C110 440 108 404 108 380 C108 344 106 304 101 275 L99 275 C94 304 92 344 92 380 C92 404 90 440 92 467 \
    C93 476 94 485 92 493 L72 493 C69 490 73 484 76 476 C70 452 66 412 68 380 C64 344 58 304 59 258 \
    C60 240 69 228 69 210 C68 190 60 168 60 140 C52 165 50 200 48 228 C46 250 45 276 45 290 \
    C45 300 40 306 34 302 C27 296 26 280 28 266 C28 250 31 225 32 200 C32 178 35 150 36 124 \
    C36 112 40 101 50 96 C62 90 82 86 91 80 L92 66 C85 63 78 52 78 38 C78 22 88 11 100 11 Z
    """

    /// Parsed once in viewBox units; `path(in:)` only scales it.
    private static let unitPath: Path = {
        var path = Path()
        var command: Character = "M"
        var numbers: [CGFloat] = []

        func flush() {
            let points = stride(from: 0, to: numbers.count - 1, by: 2).map { CGPoint(x: numbers[$0], y: numbers[$0 + 1]) }
            switch command {
            case "M" where points.count == 1: path.move(to: points[0])
            case "L" where points.count == 1: path.addLine(to: points[0])
            case "C" where points.count == 3: path.addCurve(to: points[2], control1: points[0], control2: points[1])
            case "Z": path.closeSubpath()
            default: break
            }
            numbers.removeAll()
        }

        for token in svgPath.split(whereSeparator: \.isWhitespace) {
            if let letter = token.first, letter.isLetter {
                flush()
                command = letter
                if let value = Double(token.dropFirst()) { numbers.append(value) }
            } else if let value = Double(token) {
                numbers.append(value)
            }
        }
        flush()
        return path
    }()

    func path(in rect: CGRect) -> Path {
        let scale = min(rect.width / Self.viewBox.width, rect.height / Self.viewBox.height)
        let offset = CGPoint(x: rect.midX - Self.viewBox.width * scale / 2, y: rect.midY - Self.viewBox.height * scale / 2)
        return Self.unitPath.applying(CGAffineTransform(translationX: offset.x, y: offset.y).scaledBy(x: scale, y: scale))
    }
}

#Preview {
    PainBodyFigure(accessibilityDescription: SampleData.thomas.painLocation)
        .frame(height: 330)
}
