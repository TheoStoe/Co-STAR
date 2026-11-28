import SwiftUI

/// Who the session was with: photo placeholder, name, complaint and key facts, plus the way into the transcript.
struct FeedbackPatientCard: View {
    let patientCase: PatientCase
    let onReadTranscript: () -> Void

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 12))
            : AnyLayout(HStackLayout(alignment: .center, spacing: 14))
        VStack(alignment: .leading, spacing: 12) {
            layout {
                RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .fill(.fill.tertiary)
                    .frame(width: 64, height: 80)
                    .overlay {
                        Image(systemName: "photo")
                            .font(.title3)
                            .foregroundStyle(.tertiary)
                    }
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 4) {
                    Text(patientCase.title)
                        .font(.title3.bold())
                    Text(patientCase.chiefComplaint)
                        .font(.subheadline.weight(.semibold))
                    Text(patientCase.keyFacts.joined(separator: " · "))
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .accessibilityElement(children: .combine)
            }
            Button("Read Transcript", systemImage: "text.quote", action: onReadTranscript)
                .buttonStyle(.bordered)
                .buttonBorderShape(.capsule)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(14)
        .glassCard(cornerRadius: 22)
    }
}

#Preview {
    FeedbackPatientCard(patientCase: SampleData.thomas, onReadTranscript: {})
        .padding()
}
