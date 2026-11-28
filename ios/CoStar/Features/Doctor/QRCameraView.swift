import AVFoundation
import SwiftUI

/// Live back-camera preview that reports QR codes. Needs camera access; the Simulator has no camera.
struct QRCameraView: UIViewRepresentable {
    let onScan: (String) -> Void

    static var hasCamera: Bool { AVCaptureDevice.default(for: .video) != nil }

    func makeUIView(context: Context) -> PreviewView {
        let view = PreviewView()
        view.previewLayer.videoGravity = .resizeAspectFill
        context.coordinator.start(in: view)
        return view
    }

    func updateUIView(_ uiView: PreviewView, context: Context) {
        context.coordinator.onScan = onScan
    }

    static func dismantleUIView(_ uiView: PreviewView, coordinator: Coordinator) {
        coordinator.stop()
    }

    func makeCoordinator() -> Coordinator {
        Coordinator(onScan: onScan)
    }

    final class PreviewView: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
        var previewLayer: AVCaptureVideoPreviewLayer { layer as! AVCaptureVideoPreviewLayer }

        private var rotationCoordinator: AVCaptureDevice.RotationCoordinator?
        private var rotationObservation: NSKeyValueObservation?

        /// Keeps the video upright when the iPad rotates; the iPhone is portrait-only, so the angle never changes there.
        func followRotation(of device: AVCaptureDevice) {
            let coordinator = AVCaptureDevice.RotationCoordinator(device: device, previewLayer: previewLayer)
            rotationCoordinator = coordinator
            rotationObservation = coordinator.observe(\.videoRotationAngleForHorizonLevelPreview, options: [.initial, .new]) { @Sendable [weak self] _, _ in
                Task { @MainActor in self?.applyRotation() }
            }
        }

        // The coordinator reports 0 until the layer is in a window, so apply again once it is.
        override func didMoveToWindow() {
            super.didMoveToWindow()
            applyRotation()
        }

        private func applyRotation() {
            guard let angle = rotationCoordinator?.videoRotationAngleForHorizonLevelPreview,
                  let connection = previewLayer.connection,
                  connection.isVideoRotationAngleSupported(angle) else { return }
            connection.videoRotationAngle = angle
        }
    }

    @MainActor
    final class Coordinator: NSObject, AVCaptureMetadataOutputObjectsDelegate {
        var onScan: (String) -> Void
        private let capture = CaptureSession()
        private var lastScan: (text: String, at: ContinuousClock.Instant)?

        init(onScan: @escaping (String) -> Void) {
            self.onScan = onScan
        }

        func start(in view: PreviewView) {
            let session = capture.session
            guard let device = AVCaptureDevice.default(for: .video),
                  let input = try? AVCaptureDeviceInput(device: device),
                  session.canAddInput(input) else { return }
            session.addInput(input)
            let output = AVCaptureMetadataOutput()
            guard session.canAddOutput(output) else { return }
            session.addOutput(output)
            output.setMetadataObjectsDelegate(self, queue: .main)
            output.metadataObjectTypes = [.qr]
            view.previewLayer.session = session
            view.followRotation(of: device)
            capture.run()
        }

        func stop() {
            capture.stop()
        }

        nonisolated func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput metadataObjects: [AVMetadataObject], from connection: AVCaptureConnection) {
            let texts = metadataObjects.compactMap { ($0 as? AVMetadataMachineReadableCodeObject)?.stringValue }
            MainActor.assumeIsolated {
                for text in texts { report(text) }
            }
        }

        /// The camera sees the same code many times a second; report it again only after a pause.
        private func report(_ text: String) {
            let now = ContinuousClock.now
            if let lastScan, lastScan.text == text, now - lastScan.at < .seconds(3) { return }
            lastScan = (text, now)
            onScan(text)
        }
    }
}

/// Starting and stopping a capture session blocks, so it happens off the main thread.
private final class CaptureSession: @unchecked Sendable {
    let session = AVCaptureSession()
    private let queue = DispatchQueue(label: "app.costar.camera")

    func run() {
        queue.async { self.session.startRunning() }
    }

    func stop() {
        queue.async { self.session.stopRunning() }
    }
}
