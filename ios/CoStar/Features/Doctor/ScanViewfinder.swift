import AVFoundation
import SwiftUI

/// Camera viewfinder for pairing: the live camera scans QR codes when there is one (not in the Simulator), otherwise a dark placeholder.
struct ScanViewfinder: View {
    var isConnected: Bool
    /// Called with the text of each QR code the camera sees.
    var onScan: ((String) -> Void)?

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var isCameraAllowed = false

    var body: some View {
        ZStack {
            // Stands in for the camera feed, which is dark in both appearances.
            RoundedRectangle(cornerRadius: 36, style: .continuous)
                .fill(LinearGradient(colors: [Color(white: 0.23), Color(white: 0.11)], startPoint: .topLeading, endPoint: .bottomTrailing))
            if isCameraAllowed, !isConnected, let onScan {
                QRCameraView(onScan: onScan)
                    .clipShape(.rect(cornerRadius: 36, style: .continuous))
                    .transition(.opacity)
            }
            RoundedRectangle(cornerRadius: 10, style: .continuous)
                .fill(.white.opacity(0.08))
                .padding(70)
            ViewfinderCorners()
                .stroke(isConnected ? Color.green : Color.white, style: StrokeStyle(lineWidth: 5, lineCap: .round))
                .padding(24)
            if !isConnected {
                ScanLine(isAnimated: !reduceMotion)
                    .transition(.opacity)
            }
        }
        .frame(width: 280, height: 280)
        .animation(.easeInOut(duration: 0.2), value: isConnected)
        .accessibilityElement()
        .accessibilityLabel("Camera viewfinder")
        .accessibilityAddTraits(.isImage)
        .task {
            guard onScan != nil, QRCameraView.hasCamera else { return }
            isCameraAllowed = await AVCaptureDevice.requestAccess(for: .video)
        }
    }
}

/// Four rounded L-shaped brackets marking the scan area.
private struct ViewfinderCorners: Shape {
    var length: CGFloat = 44
    var radius: CGFloat = 16

    func path(in rect: CGRect) -> Path {
        var path = Path()
        let corners: [(CGPoint, CGFloat, CGFloat)] = [
            (CGPoint(x: rect.minX, y: rect.minY), 1, 1),
            (CGPoint(x: rect.maxX, y: rect.minY), -1, 1),
            (CGPoint(x: rect.minX, y: rect.maxY), 1, -1),
            (CGPoint(x: rect.maxX, y: rect.maxY), -1, -1),
        ]
        for (corner, dx, dy) in corners {
            path.move(to: CGPoint(x: corner.x, y: corner.y + dy * length))
            path.addArc(tangent1End: corner, tangent2End: CGPoint(x: corner.x + dx * length, y: corner.y), radius: radius)
            path.addLine(to: CGPoint(x: corner.x + dx * length, y: corner.y))
        }
        return path
    }
}

/// A glowing line sweeping slowly up and down; parked in the middle when Reduce Motion is on.
private struct ScanLine: View {
    var isAnimated: Bool
    var period: TimeInterval = 4.8

    var body: some View {
        TimelineView(.animation(paused: !isAnimated)) { context in
            GeometryReader { proxy in
                Capsule()
                    .fill(.white)
                    .frame(height: 2)
                    .shadow(color: .white.opacity(0.8), radius: 6)
                    .padding(.horizontal, 34)
                    .offset(y: proxy.size.height * position(at: context.date))
            }
        }
        .accessibilityHidden(true)
    }

    /// Eases between 8 % and 88 % of the height.
    private func position(at date: Date) -> CGFloat {
        guard isAnimated else { return 0.48 }
        let phase = date.timeIntervalSinceReferenceDate.truncatingRemainder(dividingBy: period) / period
        return 0.48 - 0.4 * cos(phase * 2 * .pi)
    }
}

#Preview {
    VStack(spacing: 20) {
        ScanViewfinder(isConnected: false)
        ScanViewfinder(isConnected: true)
    }
}
