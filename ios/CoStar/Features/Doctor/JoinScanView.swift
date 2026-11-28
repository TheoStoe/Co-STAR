// Owned by: Doctor agent. Inputs: none (AppRouter, PracticeSession and coStarService from the environment).
import SwiftUI

struct JoinScanView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session
    @Environment(\.coStarService) private var service
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var isEnteringCode = false
    @State private var code = ""
    @State private var isJoining = false
    @State private var joinError: String?

    /// Joined the patient's session; its case is now the session's case.
    private var isConnected: Bool { session.id != nil }

    var body: some View {
        DoctorFittingScroll {
            VStack(spacing: 24) {
                Text("Scan the Patient’s Code")
                    .font(.largeTitle.bold())
                    .multilineTextAlignment(.center)
                    .padding(.top, 24)
                Spacer(minLength: 0)
                ScanViewfinder(isConnected: isConnected) { scanned in
                    guard let code = PairingCode(scanned: scanned) else { return }
                    Task { await join(code) }
                }
                Button("Enter Code", systemImage: "keyboard") {
                    code = ""
                    isEnteringCode = true
                }
                .buttonStyle(.glass)
                .controlSize(.large)
                .disabled(isConnected || isJoining)
                Spacer(minLength: 0)
                PairingStatusLine(isConnected: isConnected, partnerName: session.patientCase.name)
            }
            .padding(.horizontal)
            .padding(.bottom)
            .readableWidth()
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
            // No 800 pt wide button on iPad; a no-op on iPhone.
            .readableWidth(520)
            .padding(.horizontal)
        }
        .alert("Enter Code", isPresented: $isEnteringCode) {
            TextField("6-digit code", text: $code)
                .keyboardType(.numberPad)
                .textContentType(.oneTimeCode)
            Button("Cancel", role: .cancel) {}
            Button("Join") {
                guard let code = PairingCode(scanned: code) else { return }
                Task { await join(code) }
            }
        } message: {
            Text("Type the 6-digit code shown on your partner’s phone.")
        }
        .alert("Couldn’t Join", isPresented: Binding(get: { joinError != nil }, set: { if !$0 { joinError = nil } })) {
            Button("OK", role: .cancel) {}
        } message: {
            Text(joinError ?? "")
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
    }

    private func join(_ code: PairingCode) async {
        guard !isJoining, !isConnected, joinError == nil else { return }
        isJoining = true
        defer { isJoining = false }
        do {
            try await session.join(code: code, using: service)
        } catch CoStarServiceError.notFound {
            joinError = "No session has the code \(code.formatted). Check the code on your partner’s phone."
        } catch CoStarServiceError.conflict(let reason) {
            joinError = reason.isEmpty ? "Another doctor has already joined this session." : reason + "."
        } catch {
            joinError = "Check your connection and try again."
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
