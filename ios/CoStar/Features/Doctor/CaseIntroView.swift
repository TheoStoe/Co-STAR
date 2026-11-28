// Owned by: Doctor agent. Inputs: none (AppRouter and PracticeSession from the environment).
import SwiftUI

struct CaseIntroView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session
    @Environment(\.coStarService) private var service
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass

    @State private var isStarting = false
    @State private var startFailed = false

    var body: some View {
        let patientCase = session.patientCase
        DoctorFittingScroll {
            VStack(alignment: .leading, spacing: 0) {
                PatientHeader(patientCase: patientCase)
                    .padding(.top, 20)
                // On iPad a flexible gap would leave the reason floating mid-screen; keep it with the header.
                if horizontalSizeClass == .regular {
                    Color.clear.frame(height: 40)
                } else {
                    Spacer(minLength: 32)
                }
                ReasonForVisit(quote: patientCase.reasonForVisit)
                Spacer(minLength: 32)
            }
            .padding(.horizontal, 20)
            .padding(.bottom)
            .frame(maxWidth: .infinity, alignment: .leading)
            .readableWidth()
        }
        .navigationTitle(patientCase.caseType.capitalized)
        .toolbarTitleDisplayMode(.inline)
        .safeAreaBar(edge: .bottom) {
            Button {
                Task { await start() }
            } label: {
                Text("Ready")
                    .frame(maxWidth: .infinity)
            }
            .primaryActionStyle()
            .controlSize(.large)
            .disabled(isStarting)
            // No 800 pt wide button on iPad; a no-op on iPhone.
            .readableWidth(520)
            .padding(.horizontal)
        }
        .alert("Couldn’t Start", isPresented: $startFailed) {
            Button("OK", role: .cancel) {}
        } message: {
            Text("Check your connection and try again.")
        }
    }

    /// With the AI patient the backend makes the session now; a partner session already exists from joining.
    private func start() async {
        isStarting = true
        defer { isStarting = false }
        do {
            try await session.create(using: service)
            router.push(.doctorLive)
        } catch {
            startFailed = true
        }
    }
}

/// Painted portrait beside the name, with the case length as a non-interactive chip.
private struct PatientHeader: View {
    let patientCase: PatientCase

    var body: some View {
        HStack(spacing: 16) {
            PatientPortraitView(patientCase: patientCase)

            VStack(alignment: .leading, spacing: 10) {
                Text(patientCase.title)
                    .font(.largeTitle.bold())
                    .accessibilityAddTraits(.isHeader)
                CaseLengthChip(minutes: patientCase.lengthMinutes)
            }
        }
    }
}

/// Plain content chip so the length reads as information, not as a tappable glass toolbar button.
private struct CaseLengthChip: View {
    let minutes: Int

    var body: some View {
        Label("\(minutes) min", systemImage: "timer")
            .font(.subheadline.weight(.semibold))
            .monospacedDigit()
            .padding(.horizontal, 12)
            .padding(.vertical, 6)
            .background(.fill.tertiary, in: .capsule)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("Length \(minutes) minutes")
    }
}

private struct ReasonForVisit: View {
    let quote: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Reason for Visit")
                .font(.footnote)
                .foregroundStyle(.secondary)
            Text(quote)
                .font(.title.weight(.semibold))
                .fixedSize(horizontal: false, vertical: true)
            Label("Take your own notes", systemImage: "pencil.line")
                .font(.callout.weight(.medium))
                .foregroundStyle(.secondary)
                .padding(.top, 16)
        }
    }
}

#Preview {
    NavigationStack {
        CaseIntroView()
    }
    .previewEnvironment()
}
