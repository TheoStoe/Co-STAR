import SwiftUI

/// "Last score 21 of 30 points" with the selected period's delta on the trailing side.
struct OverviewScoreHeader: View {
    let lastScore: Int
    let maxScore: Int
    let period: ScorePeriod?

    @ScaledMetric(relativeTo: .largeTitle) private var scoreSize = 56

    private var delta: Int { period?.totalDelta ?? 0 }

    var body: some View {
        HStack(alignment: .lastTextBaseline) {
            VStack(alignment: .leading, spacing: 0) {
                Text("Last score")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text(lastScore, format: .number)
                        .font(.system(size: scoreSize, weight: .bold, design: .rounded))
                        .monospacedDigit()
                    Text("of \(maxScore) points")
                        .font(.title3.weight(.semibold))
                        .foregroundStyle(.secondary)
                }
            }
            Spacer()
            OverviewDeltaLabel(change: delta)
                .font(.title2.bold())
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Last score \(lastScore) of \(maxScore)")
        .accessibilityValue(OverviewDeltaLabel.spoken(delta, period: period?.kind))
    }
}

/// Signed delta with a shape cue, so the change never relies on colour alone.
struct OverviewDeltaLabel: View {
    let change: Int

    var body: some View {
        HStack(spacing: 4) {
            Image(systemName: change > 0 ? "arrow.up" : change < 0 ? "arrow.down" : "minus")
                .imageScale(.small)
                .fontWeight(.bold)
                .foregroundStyle(change > 0 ? AnyShapeStyle(.green) : AnyShapeStyle(.secondary))
            Text(change, format: .number.sign(strategy: .always(includingZero: false)))
                .monospacedDigit()
                .contentTransition(.numericText(value: Double(change)))
        }
    }

    static func spoken(_ change: Int, period: PeriodKind? = nil) -> String {
        let suffix = period.map { " in \($0.overviewTitle.lowercased())" } ?? ""
        switch change {
        case 0: return "No change\(suffix)"
        case 1...: return "Up \(change)\(suffix)"
        default: return "Down \(-change)\(suffix)"
        }
    }
}

#Preview {
    OverviewScoreHeader(lastScore: 21, maxScore: 30, period: SampleData.overview.period(.sixMonths))
        .padding()
        .previewEnvironment()
}
