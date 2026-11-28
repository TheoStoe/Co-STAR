import SwiftUI

/// One spoken turn as a chat bubble with speaker and start time: doctor on the right, patient on the left.
struct TranscriptBubble: View {
    let turn: TranscriptTurn
    let speakerName: String

    private var isDoctor: Bool { turn.speaker == .doctor }

    var body: some View {
        VStack(alignment: isDoctor ? .trailing : .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Text(speakerName)
                    .font(.footnote.weight(.semibold))
                Text(ElapsedTime.format(turn.seconds))
                    .font(.footnote)
                    .monospacedDigit()
            }
            .foregroundStyle(.secondary)
            Text(turn.text)
                .padding(.horizontal, 14)
                .padding(.vertical, 10)
                .background(isDoctor ? AnyShapeStyle(.fill.secondary) : AnyShapeStyle(.fill.tertiary),
                            in: .rect(cornerRadius: 18, style: .continuous))
        }
        // Keeps bubble lines readable in wide iPad layouts; iPhone rows are narrower than this anyway.
        .frame(maxWidth: 520, alignment: isDoctor ? .trailing : .leading)
        .padding(isDoctor ? .leading : .trailing, 48)
        .frame(maxWidth: .infinity, alignment: isDoctor ? .trailing : .leading)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(speakerName), \(turn.text)")
    }
}

#Preview {
    VStack {
        ForEach(SampleData.thomasTranscript.prefix(4)) { turn in
            TranscriptBubble(turn: turn, speakerName: turn.speaker == .patient ? "Thomas" : "Doctor")
        }
    }
    .padding()
}
