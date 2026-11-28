// Owned by: Patient agent. Inputs: none (AppRouter, PracticeSession and coStarService from the environment).
import SwiftUI

struct PairShowCodeView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session
    @Environment(\.coStarService) private var service

    @State private var code: PairingCode?
    @State private var status: PairingStatus = .waiting

    var body: some View {
        ScrollView {
            VStack(spacing: 28) {
                Text("Let the Doctor Scan")
                    .font(.largeTitle.bold())
                    .multilineTextAlignment(.center)
                    .accessibilityAddTraits(.isHeader)

                if let code {
                    PairingQRCode(code: code)
                    PairingCodeText(code: code)
                } else {
                    ProgressView()
                        .frame(height: 240)
                }

                PairingStatusLine(status: status)
            }
            .frame(maxWidth: .infinity)
            .padding()
        }
        .scrollBounceBehavior(.basedOnSize)
        .navigationTitle(session.patientCase.title)
        .toolbarTitleDisplayMode(.inline)
        .safeAreaBar(edge: .bottom) {
            Button {
                router.push(.patientLive)
            } label: {
                Text("Start")
                    .frame(maxWidth: .infinity)
            }
            .primaryActionStyle()
            .buttonBorderShape(.capsule)
            .controlSize(.large)
            .disabled(status != .joined)
            .padding(.horizontal)
        }
        .sensoryFeedback(.success, trigger: status) { _, newValue in newValue == .joined }
        .onChange(of: status) { _, newValue in
            if newValue == .joined {
                AccessibilityNotification.Announcement("Doctor joined").post()
            }
        }
        .task {
            guard let code = try? await service.pairingCode() else { return }
            self.code = code
            for await status in service.pairingStatus(for: code) {
                self.status = status
            }
        }
    }
}

/// "or enter code" and the six digits, which VoiceOver reads one by one.
private struct PairingCodeText: View {
    let code: PairingCode

    @ScaledMetric(relativeTo: .largeTitle) private var digitSize: CGFloat = 44

    var body: some View {
        VStack(spacing: 4) {
            Text("or enter code")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            Text(code.formatted)
                .font(.system(size: digitSize, weight: .bold))
                .monospacedDigit()
                .textSelection(.enabled)
                .accessibilityLabel(Text(code.digits).speechSpellsOutCharacters())
        }
    }
}

/// Spinner while waiting, a green checkmark once the doctor has joined.
private struct PairingStatusLine: View {
    let status: PairingStatus

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        HStack(spacing: 8) {
            switch status {
            case .waiting:
                ProgressView()
                Text("Waiting for doctor")
                    .foregroundStyle(.secondary)
            case .joined:
                Image(systemName: "checkmark.circle.fill")
                    .foregroundStyle(.green)
                    .transition(reduceMotion ? .opacity : .scale.combined(with: .opacity))
                Text("Doctor joined")
            }
        }
        .font(.headline)
        .animation(reduceMotion ? .easeInOut : .spring, value: status)
        .accessibilityElement(children: .combine)
    }
}

#Preview {
    NavigationStack {
        PairShowCodeView()
    }
    .previewEnvironment(role: .patient, partner: .partner)
}
