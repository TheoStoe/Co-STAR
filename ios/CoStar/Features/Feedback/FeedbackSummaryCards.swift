import SwiftUI

/// Score ring + summary, then Strength + Next Time: content cards on the grouped background, never glass.
struct FeedbackSummaryCards: View {
    let feedback: Feedback

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        // Side-by-side cards stack vertically at accessibility text sizes.
        let layout = dynamicTypeSize.isAccessibilitySize ? AnyLayout(VStackLayout(spacing: 10)) : AnyLayout(HStackLayout(spacing: 10))
        VStack(spacing: 10) {
            layout {
                FeedbackCard {
                    VStack(spacing: 8) {
                        FeedbackScoreGauge(score: feedback.totalScore, maxScore: feedback.maxScore)
                        FeedbackDeltaLabel(change: feedback.changeSinceLast)
                    }
                    .frame(maxWidth: .infinity)
                }
                FeedbackCard {
                    Text(feedback.summary)
                        .font(.subheadline)
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
                }
            }
            .fixedSize(horizontal: false, vertical: true)
            layout {
                FeedbackHighlightCard(title: "Strength", text: feedback.strength, systemImage: "hand.thumbsup", isProminent: false)
                FeedbackHighlightCard(title: "Next Time", text: feedback.nextTime, systemImage: "arrow.forward", isProminent: true)
            }
            .fixedSize(horizontal: false, vertical: true)
        }
    }
}

/// Rounded content card; the prominent variant inverts to the primary color.
private struct FeedbackCard<Content: View>: View {
    var isProminent = false
    @ViewBuilder let content: Content

    var body: some View {
        content
            .padding(14)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .foregroundStyle(isProminent ? AnyShapeStyle(.background) : AnyShapeStyle(.primary))
            .background(isProminent ? AnyShapeStyle(.primary) : AnyShapeStyle(Color(.secondarySystemGroupedBackground)),
                        in: .rect(cornerRadius: 22))
    }
}

private struct FeedbackHighlightCard: View {
    let title: String
    let text: String
    let systemImage: String
    let isProminent: Bool

    var body: some View {
        FeedbackCard(isProminent: isProminent) {
            VStack(alignment: .leading, spacing: 8) {
                Image(systemName: systemImage)
                    .font(.subheadline.weight(.semibold))
                    .frame(width: 30, height: 30)
                    .background(isProminent ? AnyShapeStyle(.background.opacity(0.18)) : AnyShapeStyle(.fill.tertiary), in: .circle)
                    .accessibilityHidden(true)
                Text(title)
                    .font(.footnote)
                    .opacity(0.65)
                Text(text)
                    .font(.headline)
            }
        }
        .accessibilityElement(children: .combine)
    }
}

/// The total score as a native `Gauge`, drawn as a ring.
private struct FeedbackScoreGauge: View {
    let score: Int
    let maxScore: Int

    @ScaledMetric(relativeTo: .largeTitle) private var numberSize: CGFloat = 40

    var body: some View {
        Gauge(value: Double(score), in: 0...Double(maxScore)) {
            Text("Score")
        } currentValueLabel: {
            VStack(spacing: 0) {
                Text(score, format: .number)
                    .font(.system(size: numberSize, weight: .heavy, design: .rounded))
                    .monospacedDigit()
                Text("of \(maxScore)")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
        }
        .gaugeStyle(FeedbackScoreRingStyle())
        .accessibilityValue("\(score) of \(maxScore) points")
    }
}

/// Circular gauge for iOS, where `.circular` is watchOS-only (hig-notes §6).
struct FeedbackScoreRingStyle: GaugeStyle {
    @ScaledMetric(relativeTo: .largeTitle) private var diameter: CGFloat = 120
    private let lineWidth: CGFloat = 10

    func makeBody(configuration: Configuration) -> some View {
        ZStack {
            Circle()
                .stroke(.fill.secondary, lineWidth: lineWidth)
            Circle()
                .trim(from: 0, to: configuration.value)
                .stroke(.primary, style: StrokeStyle(lineWidth: lineWidth, lineCap: .round))
                .rotationEffect(.degrees(-90))
            configuration.currentValueLabel
        }
        .padding(lineWidth / 2)
        .frame(width: diameter, height: diameter)
    }
}

/// "+2 since last": green only together with the arrow and sign.
private struct FeedbackDeltaLabel: View {
    let change: Int

    var body: some View {
        // An HStack, not a Label: the Label's icon column left a wide gap before the text.
        HStack(spacing: 3) {
            Image(systemName: change > 0 ? "arrow.up" : change < 0 ? "arrow.down" : "equal")
                .foregroundStyle(change > 0 ? AnyShapeStyle(.green) : AnyShapeStyle(.secondary))
            Text(change == 0 ? "Same as last" : "\(change.formatted(.number.sign(strategy: .always()))) since last")
                .monospacedDigit()
        }
        .font(.footnote.weight(.semibold))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(change == 0 ? "Same as last session" : change > 0 ? "Up \(change) since last session" : "Down \(-change) since last session")
    }
}

#Preview {
    ScrollView {
        FeedbackSummaryCards(feedback: SampleData.thomasFeedback)
            .padding()
    }
    .background(Color(.systemGroupedBackground))
}
