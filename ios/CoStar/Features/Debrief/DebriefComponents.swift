import SwiftUI

/// Informational "Doctor" and "Patient" badges: both phones show the same shared debrief.
struct DebriefRoleBadges: View {
    var body: some View {
        HStack(spacing: 8) {
            badge("Doctor", systemImage: "stethoscope", isFilled: true)
            badge("Patient", systemImage: "person.fill", isFilled: false)
        }
    }

    private func badge(_ title: String, systemImage: String, isFilled: Bool) -> some View {
        HStack(spacing: 6) {
            Image(systemName: systemImage)
                .font(.caption.weight(.semibold))
                .foregroundStyle(isFilled ? AnyShapeStyle(.background) : AnyShapeStyle(.primary))
                .frame(width: 24, height: 24)
                .background(isFilled ? AnyShapeStyle(.primary) : AnyShapeStyle(.fill.secondary), in: .circle)
            Text(title)
                .font(.subheadline.weight(.semibold))
        }
        .padding(.leading, 4)
        .padding(.trailing, 12)
        .padding(.vertical, 4)
        .background(.fill.tertiary, in: .capsule)
        .accessibilityElement(children: .combine)
    }
}

/// Topic name plus its scoring category; the name dims once the topic is covered.
struct DebriefTopicLabel: View {
    let topic: DebriefTopic

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(topic.name)
                .font(.title3.bold())
                .foregroundStyle(topic.isDone ? .tertiary : .primary)
                .frame(maxWidth: .infinity, alignment: .leading)
            Text(topic.category.displayName)
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
    }
}

/// Large checkable row: a check circle that fills when on, on a content card (no glass).
struct DebriefTopicToggleStyle: ToggleStyle {
    func makeBody(configuration: Configuration) -> some View {
        Button {
            configuration.isOn.toggle()
        } label: {
            HStack(spacing: 14) {
                Image(systemName: configuration.isOn ? "checkmark.circle.fill" : "circle")
                    .font(.title2)
                    .foregroundStyle(configuration.isOn ? AnyShapeStyle(.tint) : AnyShapeStyle(.tertiary))
                    .contentTransition(.symbolEffect(.replace))
                    .accessibilityHidden(true)
                configuration.label
            }
            .padding(.horizontal, 18)
            .padding(.vertical, 16)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(.fill.quaternary, in: .rect(cornerRadius: 22))
            .contentShape(.rect(cornerRadius: 22))
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(configuration.isOn ? [.isToggle, .isSelected] : .isToggle)
        .sensoryFeedback(.selection, trigger: configuration.isOn)
    }
}

/// Large mic button with pulsing rings and a running "Listening · m:ss" status.
struct DebriefListeningControl: View {
    @Binding var isListening: Bool
    /// False on the patient's phone, which does not record and only reflects the state.
    var isInteractive = true

    @State private var listenedSeconds = 0

    private let diameter: CGFloat = 112

    var body: some View {
        VStack(spacing: 14) {
            ZStack {
                if isListening {
                    PulsingRings()
                        .frame(width: diameter, height: diameter)
                }
                Button(isListening ? "Pause listening" : "Resume listening",
                       systemImage: isListening ? "mic.fill" : "mic.slash.fill") {
                    isListening.toggle()
                }
                .labelStyle(DebriefMicLabelStyle(diameter: diameter))
                .primaryActionStyle()
                .buttonBorderShape(.circle)
                .contentTransition(.symbolEffect(.replace))
                .sensoryFeedback(trigger: isListening) { _, listening in
                    listening ? .start : .stop
                }
                .allowsHitTesting(isInteractive)
                .accessibilityHidden(!isInteractive)
            }
            // Room for the rings, which grow to 1.45x the circle.
            .padding(diameter * 0.22)

            status
        }
        .task(id: isListening) {
            guard isListening else { return }
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(1))
                if !Task.isCancelled { listenedSeconds += 1 }
            }
        }
    }

    private var status: some View {
        HStack(spacing: 8) {
            if isListening {
                LiveDot()
                Text("Listening · \(Duration.seconds(listenedSeconds).formatted(.time(pattern: .minuteSecond)))")
                    .monospacedDigit()
            } else {
                Text("Paused")
            }
        }
        .font(.headline)
        .frame(minHeight: 24)
        .accessibilityElement(children: .combine)
    }
}

/// Icon-only label sized to the design's 112 pt circle; the title stays the accessibility label.
private struct DebriefMicLabelStyle: LabelStyle {
    let diameter: CGFloat

    func makeBody(configuration: Configuration) -> some View {
        configuration.icon
            .font(.system(size: diameter * 0.34, weight: .medium))
            .frame(width: diameter * 0.8, height: diameter * 0.8)
    }
}
