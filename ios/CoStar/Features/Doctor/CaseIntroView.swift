// Owned by: Doctor agent. Inputs: none (AppRouter and PracticeSession from the environment).
import SwiftUI

struct CaseIntroView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session

    var body: some View {
        let patientCase = session.patientCase
        DoctorFittingScroll {
            VStack(alignment: .leading, spacing: 0) {
                PatientHeader(patientCase: patientCase)
                    .padding(.top, 20)
                Spacer(minLength: 32)
                ReasonForVisit(quote: patientCase.reasonForVisit)
                Spacer(minLength: 32)
            }
            .padding(.horizontal, 20)
            .padding(.bottom)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .navigationTitle(patientCase.caseType.capitalized)
        .toolbarTitleDisplayMode(.inline)
        .safeAreaBar(edge: .bottom) {
            Button {
                router.push(.doctorLive)
            } label: {
                Text("Ready")
                    .frame(maxWidth: .infinity)
            }
            .primaryActionStyle()
            .controlSize(.large)
            .padding(.horizontal)
        }
    }
}

/// Photo placeholder beside the name, with the case length as a non-interactive chip.
private struct PatientHeader: View {
    let patientCase: PatientCase

    var body: some View {
        HStack(spacing: 16) {
            RoundedRectangle(cornerRadius: 26, style: .continuous)
                .fill(.fill.tertiary)
                .frame(width: 120, height: 150)
                .overlay {
                    Image(systemName: "photo")
                        .font(.title)
                        .foregroundStyle(.tertiary)
                }
                .accessibilityElement()
                .accessibilityLabel("Patient photo placeholder")
                .accessibilityAddTraits(.isImage)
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
