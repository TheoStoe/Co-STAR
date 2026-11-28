import SwiftUI

/// One expandable score category: name, "7/10" and a linear gauge; expanded it shows the details as plain rows.
struct FeedbackCategoryRow: View {
    let category: ScoreCategory
    let feedback: Feedback
    @Binding var isExpanded: Bool

    var body: some View {
        DisclosureGroup(isExpanded: $isExpanded) {
            if category == .history {
                ForEach(feedback.gaps) { FeedbackGapRow(item: $0) }
                if !feedback.askedItems.isEmpty {
                    FeedbackAskedChips(items: feedback.askedItems)
                }
            } else if let rating {
                FeedbackRemarkRow(text: rating.good, systemImage: "plus", accessibilityLabel: "Went well")
                FeedbackRemarkRow(text: rating.bad, systemImage: "minus", accessibilityLabel: "To improve")
                if let quote = rating.quote {
                    Text(quote)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                }
            }
        } label: {
            header
        }
        .disclosureGroupStyle(FeedbackCategoryDisclosureStyle())
    }

    private var rating: CommunicationRating? {
        feedback.communication.first { $0.category == category }
    }

    private var score: Int {
        category == .history ? feedback.historyScore : rating?.score ?? 0
    }

    private var header: some View {
        VStack(spacing: 8) {
            HStack(alignment: .firstTextBaseline) {
                Text(category.displayName)
                    .font(.headline)
                Spacer()
                Text("\(Text(score, format: .number))\(Text("/\(category.maxScore)").foregroundStyle(.secondary))")
                    .font(.headline)
                    .monospacedDigit()
            }
            // No gauge label: linearCapacity shows it even when hidden, and the row's own label covers VoiceOver.
            Gauge(value: Double(score), in: 0...Double(category.maxScore)) {
                EmptyView()
            }
            .gaugeStyle(.linearCapacity)
            .tint(.primary)
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(category.displayName)
        .accessibilityValue("\(score) of \(category.maxScore)")
    }
}

/// The default style centres its chevron on the whole label; this one puts it on the title line.
private struct FeedbackCategoryDisclosureStyle: DisclosureGroupStyle {
    func makeBody(configuration: Configuration) -> some View {
        Button {
            withAnimation { configuration.isExpanded.toggle() }
        } label: {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                configuration.label
                Image(systemName: "chevron.right")
                    .font(.footnote.weight(.semibold))
                    .foregroundStyle(.tertiary)
                    .rotationEffect(.degrees(configuration.isExpanded ? 90 : 0))
                    .accessibilityHidden(true)
            }
            .contentShape(.rect)
        }
        .buttonStyle(.plain)
        .accessibilityValue(configuration.isExpanded ? "Expanded" : "Collapsed")
        if configuration.isExpanded {
            configuration.content
        }
    }
}

/// A missed or skipped checklist item with the student's answer and a tip.
private struct FeedbackGapRow: View {
    let item: ChecklistItem

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: item.status == .missed ? "xmark" : "minus")
                .font(.subheadline.weight(.bold))
                .foregroundStyle(item.status == .missed ? AnyShapeStyle(.red) : AnyShapeStyle(.tertiary))
                .frame(width: 16)
                .accessibilityLabel(item.status.accessibilityLabel)
            VStack(alignment: .leading, spacing: 3) {
                if let finding = item.finding {
                    Text("\(Text(item.name).fontWeight(.semibold)) \(Text(finding).foregroundStyle(.secondary))")
                } else {
                    Text(item.name).fontWeight(.semibold)
                }
                if let answer = item.studentAnswer {
                    Text("You: \(answer)")
                        .foregroundStyle(.secondary)
                }
                if let tip = item.tip {
                    Text(tip)
                }
            }
            .font(.subheadline)
        }
        .accessibilityElement(children: .combine)
    }
}

/// Asked checklist items as small check chips that wrap.
private struct FeedbackAskedChips: View {
    let items: [ChecklistItem]

    var body: some View {
        FeedbackFlowLayout(spacing: 6) {
            ForEach(items) { item in
                Label(item.name, systemImage: "checkmark")
                    .labelStyle(FeedbackChipLabelStyle())
            }
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Asked")
    }
}

private struct FeedbackChipLabelStyle: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 4) {
            configuration.icon
                .font(.caption2.weight(.bold))
            configuration.title
        }
        .font(.footnote.weight(.medium))
        .padding(.horizontal, 10)
        .padding(.vertical, 6)
        .background(.fill.tertiary, in: .capsule)
    }
}

/// "+ good" / "− bad" line of a communication category; the symbol carries the meaning for VoiceOver.
private struct FeedbackRemarkRow: View {
    let text: String
    let systemImage: String
    let accessibilityLabel: String

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: systemImage)
                .font(.subheadline.weight(.bold))
                .foregroundStyle(.secondary)
                .frame(width: 16)
                .accessibilityLabel(accessibilityLabel)
            Text(text)
                .font(.subheadline)
        }
        .accessibilityElement(children: .combine)
    }
}
