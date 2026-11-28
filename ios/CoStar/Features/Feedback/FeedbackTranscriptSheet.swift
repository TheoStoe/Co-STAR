import SwiftUI

/// The whole role-play, turn by turn, with the time each turn started.
struct FeedbackTranscriptSheet: View {
    let patientCase: PatientCase
    let transcript: [TranscriptTurn]

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List(transcript) { turn in
                FeedbackTranscriptRow(turn: turn, speakerName: speakerName(for: turn.speaker))
                    .listRowSeparator(.hidden)
            }
            .listStyle(.plain)
            .overlay {
                if transcript.isEmpty {
                    ContentUnavailableView("No Transcript", systemImage: "text.quote",
                                           description: Text("Nothing was recorded in this session."))
                }
            }
            .navigationTitle("Transcript")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                }
            }
        }
    }

    /// "Doctor" and the patient's name, because the reader may have played either role.
    private func speakerName(for role: Role) -> String {
        role == .patient ? patientCase.name : role.displayName
    }
}

private struct FeedbackTranscriptRow: View {
    let turn: TranscriptTurn
    let speakerName: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline) {
                Text(speakerName)
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(turn.speaker == .doctor ? .primary : .secondary)
                Spacer()
                Text(ElapsedTime.format(turn.seconds))
                    .font(.footnote)
                    .monospacedDigit()
                    .foregroundStyle(.secondary)
            }
            Text(turn.text)
        }
        .padding(.vertical, 2)
        .accessibilityElement(children: .combine)
    }
}

#Preview {
    Color.clear
        .sheet(isPresented: .constant(true)) {
            FeedbackTranscriptSheet(patientCase: SampleData.thomas, transcript: SampleData.thomasTranscript)
        }
}
