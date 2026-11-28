import SwiftUI

/// Loading indicator built from the CoStar mark: the square swings round the ring on the logo's own offset
/// and rests in the true logo pose once per loop. Shows the static mark with a soft pulse when Reduce Motion is on.
struct LogoPlanetLoader: View {
    var size: CGFloat = 56
    var color: Color = .primary
    /// Seconds per revolution, including the rest in the logo pose.
    var period: TimeInterval = 3.9

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        TimelineView(.animation) { context in
            let time = context.date.timeIntervalSinceReferenceDate
            Canvas { canvas, canvasSize in
                let side = min(canvasSize.width, canvasSize.height)
                let centre = CGPoint(x: canvasSize.width / 2, y: canvasSize.height / 2)
                if reduceMotion {
                    PlanetDrawing.drawStatic(in: &canvas, side: side, centre: centre, color: color)
                } else {
                    let loop = max(period, 1)
                    let detailed = side >= PlanetDrawing.detailThreshold
                    let pose = PlanetPose(loopPosition: PlanetPose.fraction(time / loop), detailed: detailed)
                    PlanetDrawing.drawAnimated(in: &canvas, side: side, centre: centre, pose: pose, color: color)
                }
            }
            .opacity(reduceMotion ? 0.775 + 0.225 * cos(2 * .pi * time / 1.6) : 1)
        }
        .frame(width: size, height: size)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Loading")
    }
}

/// Pure function of the loop position; timings are loop fractions so the fit-to-frame bound holds for any period.
private struct PlanetPose {
    var armAngle: Double
    var ringShift: CGVector
    var ringSquareness: Double
    var ringBulgeAngle: Double
    var squareTilt: Double
    var squareSoftness: Double
    var starRotation: Double
    var starStretch: Double
    var twinkle: Double
    var weight: Double

    // At the default 3.9 s: about 0.58 s rest, 0.12 s lag, 0.31 s twinkle.
    static let hold = 0.15
    static let lag = 0.03
    static let twinkleSpan = 0.08
    static let maxRingShift = 0.025
    static let maxRingSquareness = 0.15
    static let maxTilt = 4 * Double.pi / 180
    static let maxWeightGain = 0.15

    // After the twinkle, before the square leaves: the exact logo.
    static let rest = PlanetPose(loopPosition: 0.5 * (twinkleSpan + hold), detailed: true)

    init(loopPosition x: Double, detailed: Bool) {
        let main = Self.phase(x)
        let lagged = Self.phase(Self.fraction(x - Self.lag))
        let speed = lagged.speed
        let laggedAngle = PlanetDrawing.logoAngle + 2 * .pi * lagged.phi

        armAngle = PlanetDrawing.logoAngle + 2 * .pi * main.phi
        // The ring gives way opposite to where the square has just been, like a counterweight.
        ringShift = CGVector(
            dx: -Self.maxRingShift * speed * cos(laggedAngle),
            dy: -Self.maxRingShift * speed * sin(laggedAngle)
        )
        ringSquareness = detailed ? Self.maxRingSquareness * speed : 0
        ringBulgeAngle = laggedAngle
        squareTilt = Self.maxTilt * speed
        squareSoftness = detailed ? speed : 0
        // 90 degrees per loop keeps the four-fold star identical at every rest.
        starRotation = .pi / 2 * lagged.phi
        // The star keeps its exact logo shape: it only travels and turns.
        starStretch = 0
        twinkle = 0
        weight = 1 + Self.maxWeightGain * speed
    }

    static func fraction(_ value: Double) -> Double {
        let f = value - value.rounded(.down)
        return f >= 1 ? 0 : f
    }

    /// Rest for `hold`, then one revolution whose speed rises and falls as 1 - cos, so value, speed and acceleration all meet at the seam.
    static func phase(_ x: Double) -> (phi: Double, speed: Double) {
        guard x > hold else { return (0, 0) }
        let v = (x - hold) / (1 - hold)
        return (v - sin(2 * .pi * v) / (2 * .pi), (1 - cos(2 * .pi * v)) / 2)
    }

    private static let twinklePeak: Double = (1..<200).map { twinkleShape(Double($0) / 200) }.max() ?? 1

    private static func twinkleShape(_ w: Double) -> Double {
        let s = sin(.pi * w)
        return s * s * (1 - w)
    }

    private static func twinkle(_ x: Double) -> Double {
        guard x < twinkleSpan else { return 0 }
        return twinkleShape(x / twinkleSpan) / twinklePeak
    }
}

private enum PlanetDrawing {
    static let detailThreshold: CGFloat = 28
    static let lineRatio = 0.033
    static let minLine = 1.5
    static let edgeMargin = 0.5

    // Logo geometry as stroke centrelines, in logo units, relative to the ring centre.
    static let ringRadius = 0.5 - lineRatio / 2
    static let squareHalf = 0.427 - lineRatio / 2
    static let armLength = 0.073 * 2.0.squareRoot()
    static let logoAngle = Double.pi / 4
    static let starTip = 0.243
    static let starInner = 0.063
    static let smallStarInnerRatio = 0.36
    static let maxSquareCorner = 0.2
    static let maxStarStretch = 0.12
    static let maxStarSquash = 0.04
    static let twinkleGain = 0.09
    static let ringSamples = 120

    /// Largest half-extent of any centreline over the loop, so the composition can be scaled to never clip.
    static let unitExtent: Double = {
        var extent = 0.0
        for step in 0..<1440 {
            let pose = PlanetPose(loopPosition: Double(step) / 1440, detailed: true)
            for path in [ring(pose), square(pose), star(pose, small: false)] {
                let box = path.boundingRect
                extent = max(extent, -box.minX, box.maxX, -box.minY, box.maxY)
            }
        }
        // Covers the peaks that fall between samples.
        return extent * 1.002
    }()

    static func baseLine(scale: Double) -> Double {
        max(minLine, lineRatio * scale)
    }

    static func animatedScale(side: CGFloat) -> Double {
        let half = Double(side) / 2 - edgeMargin
        let maxWeight = 1 + PlanetPose.maxWeightGain
        let proportional = half / (unitExtent + lineRatio * maxWeight / 2)
        if lineRatio * proportional >= minLine { return proportional }
        return (half - minLine * maxWeight / 2) / unitExtent
    }

    static func drawAnimated(in canvas: inout GraphicsContext, side: CGFloat, centre: CGPoint, pose: PlanetPose, color: Color) {
        let scale = animatedScale(side: side)
        draw(in: &canvas, centre: centre, scale: scale, line: baseLine(scale: scale) * pose.weight, pose: pose, small: side < detailThreshold, color: color)
    }

    static func drawStatic(in canvas: inout GraphicsContext, side: CGFloat, centre: CGPoint, color: Color) {
        // The logo box is symmetric about the ring centre: ring reaches left and top, square right and bottom.
        let half = Double(side) / 2
        let proportional = half / (ringRadius + lineRatio / 2)
        let scale = lineRatio * proportional >= minLine ? proportional : (half - minLine / 2) / ringRadius
        draw(in: &canvas, centre: centre, scale: scale, line: baseLine(scale: scale), pose: .rest, small: side < detailThreshold, color: color)
    }

    private static func draw(in canvas: inout GraphicsContext, centre: CGPoint, scale: Double, line: Double, pose: PlanetPose, small: Bool, color: Color) {
        let transform = CGAffineTransform(translationX: centre.x, y: centre.y).scaledBy(x: scale, y: scale)
        let shading = GraphicsContext.Shading.color(color)
        let width = CGFloat(line)

        canvas.stroke(ring(pose).applying(transform), with: shading, style: StrokeStyle(lineWidth: width, lineCap: .round, lineJoin: .round))
        // Miter keeps the resting square's outer corners sharp, as in the logo.
        canvas.stroke(square(pose).applying(transform), with: shading, style: StrokeStyle(lineWidth: width, lineCap: .round, lineJoin: .miter))
        canvas.fill(star(pose, small: small).applying(transform), with: shading)
    }

    static func armPoint(_ pose: PlanetPose, length: Double) -> CGPoint {
        CGPoint(x: length * cos(pose.armAngle), y: length * sin(pose.armAngle))
    }

    /// Circle that swells towards a superellipse only on the side facing the square.
    static func ring(_ pose: PlanetPose) -> Path {
        let centre = CGPoint(x: pose.ringShift.dx, y: pose.ringShift.dy)
        guard pose.ringSquareness > 0 else {
            return Path(ellipseIn: CGRect(x: centre.x - ringRadius, y: centre.y - ringRadius, width: 2 * ringRadius, height: 2 * ringRadius))
        }
        let exponent = 2 + 3 * pose.ringSquareness
        var path = Path()
        for index in 0..<ringSamples {
            let angle = 2 * Double.pi * Double(index) / Double(ringSamples)
            let c = cos(angle)
            let s = sin(angle)
            let superRadius = pow(pow(abs(c), exponent) + pow(abs(s), exponent), -1 / exponent)
            let facing = (1 + cos(angle - pose.ringBulgeAngle)) / 2
            let radius = ringRadius * (1 + facing * facing * (superRadius - 1))
            let point = CGPoint(x: Double(centre.x) + radius * c, y: Double(centre.y) + radius * s)
            if index == 0 {
                path.move(to: point)
            } else {
                path.addLine(to: point)
            }
        }
        path.closeSubpath()
        return path
    }

    static func square(_ pose: PlanetPose) -> Path {
        let rect = CGRect(x: -squareHalf, y: -squareHalf, width: 2 * squareHalf, height: 2 * squareHalf)
        let corner = pose.squareSoftness * maxSquareCorner * squareHalf
        let base = corner > 0 ? Path(roundedRect: rect, cornerRadius: corner, style: .continuous) : Path(rect)
        let centre = armPoint(pose, length: armLength)
        return base.applying(CGAffineTransform(translationX: centre.x, y: centre.y).rotated(by: pose.squareTilt))
    }

    /// Four-point star: tips on the axes, inner vertices on the diagonals, stretched along the direction of travel.
    static func star(_ pose: PlanetPose, small: Bool) -> Path {
        let centre = armPoint(pose, length: armLength / 2)
        let tip = starTip * (1 + twinkleGain * pose.twinkle)
        let inner = small ? starTip * smallStarInnerRatio : starInner
        let along = 1 + maxStarStretch * pose.starStretch
        let across = 1 - maxStarSquash * pose.starStretch
        let travel = pose.armAngle + .pi / 2
        let ux = cos(travel)
        let uy = sin(travel)

        var path = Path()
        for index in 0..<8 {
            let radius = index.isMultiple(of: 2) ? tip : inner
            let angle = -Double.pi / 2 + pose.starRotation + Double(index) * .pi / 4
            let px = radius * cos(angle)
            let py = radius * sin(angle)
            let a = (px * ux + py * uy) * along
            let b = (-px * uy + py * ux) * across
            let point = CGPoint(
                x: Double(centre.x) + a * ux - b * uy,
                y: Double(centre.y) + a * uy + b * ux
            )
            if index == 0 {
                path.move(to: point)
            } else {
                path.addLine(to: point)
            }
        }
        path.closeSubpath()
        return path
    }
}

#Preview {
    HStack(spacing: 24) {
        LogoPlanetLoader(size: 20)
        LogoPlanetLoader(size: 36)
        LogoPlanetLoader(size: 56)
        LogoPlanetLoader(size: 96)
    }
    .padding()
}
