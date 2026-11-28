import SwiftUI

/// Validates saved access before loading the app. A wrong or rotated password returns to the prompt.
struct TesterAccessView: View {
    let service: RemoteCoStarService
    @State private var password = ""
    @State private var savedPassword: String?
    @State private var unlockedPassword: String?
    @State private var isChecking = false
    @State private var isRestoring = true
    @State private var message: String?
    @FocusState private var passwordFocused: Bool

    var body: some View {
        Group {
            if let unlockedPassword {
                RootView().environment(\.coStarService, authorizedService(password: unlockedPassword))
            } else {
                ScrollView {
                    VStack(alignment: .leading, spacing: 22) {
                        Text("Welcome to Co-Star")
                            .font(.largeTitle.bold())
                        Text("Enter the testing password to try the app. We’ll remember it securely on this device.")
                            .foregroundStyle(.secondary)
                        if isRestoring {
                            ProgressView("Checking access…")
                        } else {
                            SecureField("Testing password", text: $password)
                                .textContentType(.password)
                                .textInputAutocapitalization(.never)
                                .autocorrectionDisabled()
                                .submitLabel(.go)
                                .padding(16)
                                .background(.background, in: .rect(cornerRadius: 16))
                                .focused($passwordFocused)
                                .privacySensitive()
                                .accessibilityIdentifier("tester-password")
                                .onSubmit { submit() }
                            if let message {
                                Text(message).font(.callout).foregroundStyle(.red)
                                    .accessibilityIdentifier("tester-access-error")
                            }
                            Button(action: submit) {
                                HStack {
                                    if isChecking { ProgressView().tint(.white) }
                                    Text(savedPassword != nil && password.isEmpty ? "Retry connection" : "Open Co-Star")
                                }
                                .frame(maxWidth: .infinity).padding(.vertical, 12)
                            }
                            .primaryActionStyle()
                            .disabled(isChecking || (password.isEmpty && savedPassword == nil))
                            .accessibilityIdentifier("tester-unlock")
                        }
                    }
                    .padding(28)
                    .glassCard()
                    .frame(maxWidth: 460)
                    .padding(24)
                    .frame(maxWidth: .infinity)
                    .padding(.top, 120)
                }
                .scrollDismissesKeyboard(.interactively)
                .background(alignment: .top) {
                    Image("HandImage").resizable().scaledToFill()
                        .frame(height: 420).clipped()
                        .mask(LinearGradient(colors: [.black.opacity(0.7), .clear], startPoint: .top, endPoint: .bottom))
                        .ignoresSafeArea()
                }
            }
        }
        .task { await restore() }
    }

    private func authorizedService(password: String) -> RemoteCoStarService {
        var service = service
        service.password = password
        return service
    }

    private func restore() async {
        do {
            savedPassword = try TesterCredentialStore.read(for: service.baseURL)
            if let savedPassword { await unlock(savedPassword) }
        } catch { message = "Couldn’t read saved access. Please enter the testing password again." }
        isRestoring = false
    }

    private func submit() {
        guard !isChecking, let candidate = password.isEmpty ? savedPassword : password else { return }
        passwordFocused = false
        Task { await unlock(candidate) }
    }

    private func unlock(_ candidate: String) async {
        isChecking = true
        message = nil
        defer { isChecking = false }
        do {
            try await service.verifyAccess(password: candidate)
            try TesterCredentialStore.save(candidate, for: service.baseURL)
            savedPassword = candidate
            password = ""
            unlockedPassword = candidate
        } catch CoStarServiceError.badStatus(401) {
            try? TesterCredentialStore.remove(for: service.baseURL)
            savedPassword = nil
            message = "That password didn’t match. Please try again."
        } catch CoStarServiceError.badStatus(429) {
            message = "Too many attempts. Please try again in a minute."
        } catch is TesterCredentialStore.StoreError {
            message = "Couldn’t save access securely. Please try again."
        } catch {
            message = "Couldn’t reach the server. Check your connection and try again."
        }
    }
}
