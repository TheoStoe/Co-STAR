// Owned by: Doctor agent. Inputs: none (AppRouter, PracticeSession and coStarService from the environment).
import SwiftUI

struct JoinScanView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session
    @Environment(\.coStarService) private var service
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var status: PairingStatus = .waiting
    @State private var enteredValidCode = false
    @State private var isEnteringCode = false
    @State private var code = ""

    private var isConnected: Bool { status == .joined || enteredValidCode }

    var body: some View {
        DoctorFittingScroll {
            VStack(spacing: 24) {
                Text("Scan the Patient’s Code")
                    .font(.largeTitle.bold())
                    .multilineTextAlignment(.center)
                    .padding(.top, 24)
                Spacer(minLength: 0)
                ScanViewfinder(isConnected: isConnected)
                Button("Enter Code", systemImage: "keyboard") {
                    code = ""
                    isEnteringCode = true
                }
                .buttonStyle(.glass)
                .controlSize(.large)
                .disabled(isConnected)
                Spacer(minLength: 0)
                PairingStatusLine(isConnected: isConnected, partnerName: session.patientCase.name)
            }
            .padding(.horizontal)
            .padding(.bottom)
            .frame(maxWidth: .infinity)
        }
        .navigationTitle("Join a Partner")
        .toolbarTitleDisplayMode(.inline)
        .safeAreaBar(edge: .bottom) {
            Button {
                router.push(.caseIntro)
            } label: {
                Text("Start")
                    .frame(maxWidth: .infinity)
            }
            .primaryActionStyle()
            .controlSize(.large)
            .disabled(!isConnected)
            .padding(.horizontal)
        }
        .alert("Enter Code", isPresented: $isEnteringCode) {
            TextField("6-digit code", text: $code)
                .keyboardType(.numberPad)
                .textContentType(.oneTimeCode)
            Button("Cancel", role: .cancel) {}
            Button("Join") {
                // Pairing is simulated: any complete 6-digit code connects.
                if code.count == 6 { enteredValidCode = true }
            }
        } message: {
            Text("Type the 6-digit code shown on your partner’s phone.")
        }
        .onChange(of: code) {
            let digits = String(code.filter(\.isNumber).prefix(6))
            if digits != code { code = digits }
        }
        .onChange(of: isConnected) {
            guard isConnected else { return }
            AccessibilityNotification.Announcement("Connected to \(session.patientCase.name)").post()
        }
        .animation(reduceMotion ? .easeInOut : .spring(duration: 0.35), value: isConnected)
        .sensoryFeedback(.success, trigger: isConnected) { _, connected in connected }
        .task {
            // Simulated scan: the sample service hands out the code the patient's phone shows.
            guard let code = try? await service.pairingCode() else { return }
            for await status in service.pairingStatus(for: code) {
                self.status = status
            }
        }
    }
}

/// "Looking for code" with a spinner, then "Connected to Thomas" with a green checkmark.
private struct PairingStatusLine: View {
    var isConnected: Bool
    var partnerName: String

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        HStack(spacing: 8) {
            if isConnected {
                Image(systemName: "checkmark.circle.fill")
                    .foregroundStyle(.green)
                    .transition(reduceMotion ? .opacity : .scale.combined(with: .opacity))
                Text("Connected to \(partnerName)")
                    .font(.headline)
            } else {
                ProgressView()
                Text("Looking for code")
                    .foregroundStyle(.secondary)
            }
        }
        .frame(minHeight: 28)
        .accessibilityElement(children: .combine)
    }
}

#Preview {
    NavigationStack {
        JoinScanView()
    }
    .previewEnvironment(partner: .partner)
}
