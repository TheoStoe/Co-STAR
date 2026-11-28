import SwiftUI

/// Per-category change of the selected period as wrapping content chips (not glass, not interactive).
struct OverviewDeltaChips: View {
    let deltas: [CategoryDelta]

    var body: some View {
        OverviewFlowLayout(spacing: 8) {
            ForEach(deltas) { delta in
                HStack(spacing: 6) {
                    Text(delta.category.displayName)
                    OverviewDeltaLabel(change: delta.change)
                        .fontWeight(.bold)
                }
                .font(.subheadline)
                .padding(.horizontal, 14)
                .padding(.vertical, 8)
                .background(.fill.tertiary, in: .capsule)
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(delta.category.displayName)
                .accessibilityValue("\(OverviewDeltaLabel.spoken(delta.change)), \(delta.from) to \(delta.to) of \(delta.max)")
            }
        }
    }
}

/// Places children left to right and wraps to a new line when the width runs out.
private struct OverviewFlowLayout: Layout {
    var spacing: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let rows = rows(for: subviews, maxWidth: proposal.width ?? .infinity)
        let height = rows.map(\.height).reduce(0, +) + spacing * CGFloat(max(rows.count - 1, 0))
        let width = rows.map(\.width).max() ?? 0
        return CGSize(width: proposal.width ?? width, height: height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var y = bounds.minY
        for row in rows(for: subviews, maxWidth: bounds.width) {
            var x = bounds.minX
            for index in row.indices {
                let size = subviews[index].sizeThatFits(.unspecified)
                subviews[index].place(at: CGPoint(x: x, y: y + (row.height - size.height) / 2), proposal: ProposedViewSize(size))
                x += size.width + spacing
            }
            y += row.height + spacing
        }
    }

    private struct Row {
        var indices: [Int] = []
        var width: CGFloat = 0
        var height: CGFloat = 0
    }

    private func rows(for subviews: Subviews, maxWidth: CGFloat) -> [Row] {
        var rows: [Row] = []
        var current = Row()
        for index in subviews.indices {
            let size = subviews[index].sizeThatFits(.unspecified)
            let needed = current.indices.isEmpty ? size.width : current.width + spacing + size.width
            if needed > maxWidth, !current.indices.isEmpty {
                rows.append(current)
                current = Row()
            }
            current.width = current.indices.isEmpty ? size.width : current.width + spacing + size.width
            current.height = max(current.height, size.height)
            current.indices.append(index)
        }
        if !current.indices.isEmpty { rows.append(current) }
        return rows
    }
}

#Preview {
    OverviewDeltaChips(deltas: SampleData.overview.period(.twoWeeks)?.deltas ?? [])
        .padding()
        .previewEnvironment()
}
