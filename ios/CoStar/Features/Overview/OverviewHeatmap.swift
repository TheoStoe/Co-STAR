import SwiftUI

/// Practice heatmap, darker = more sessions: 25 weeks of small cells, or the last 2 weeks as large cells.
struct OverviewHeatmap: View {
    let days: [DailyPractice]
    let period: PeriodKind
    let streakDays: Int

    var body: some View {
        let weeks = period == .sixMonths ? 25 : 2
        let grid = OverviewHeatmapGrid(days: days, weeks: weeks)
        Group {
            switch period {
            case .sixMonths: OverviewMonthsChart(grid: grid)
            case .twoWeeks: OverviewTwoWeeksGrid(grid: grid)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Practice sessions per day")
        .accessibilityValue("Last \(weeks) weeks, \(grid.totalSessions) sessions, \(streakDays)-day streak. Darker means more sessions.")
    }
}

/// Opacity steps of the primary colour, so the ramp flips with dark mode.
private func heatmapStyle(_ sessions: Int) -> Color {
    let opacities = [0.08, 0.25, 0.5, 0.75, 1]
    return Color.primary.opacity(opacities[min(max(sessions, 0), opacities.count - 1)])
}

/// Days laid out in Monday-first week columns ending with the current week.
private struct OverviewHeatmapGrid {
    struct Cell: Identifiable {
        let date: Date
        let week: Int
        let weekday: Int
        /// nil for days after the last entry (today).
        let sessions: Int?
        var id: Date { date }
    }

    /// Monday-first like the design, independent of the region's first weekday.
    static let calendar: Calendar = {
        var calendar = Calendar(identifier: .iso8601)
        calendar.timeZone = .current
        return calendar
    }()

    let cells: [Cell]
    let weeks: Int

    init(days: [DailyPractice], weeks: Int) {
        self.weeks = weeks
        let calendar = Self.calendar
        guard let last = days.last,
              let currentWeek = calendar.dateInterval(of: .weekOfYear, for: last.date)?.start,
              let start = calendar.date(byAdding: .weekOfYear, value: -(weeks - 1), to: currentWeek)
        else {
            cells = []
            return
        }
        let byDay = Dictionary(days.map { (calendar.startOfDay(for: $0.date), $0.sessions) }, uniquingKeysWith: +)
        let today = calendar.startOfDay(for: last.date)
        cells = (0..<(weeks * 7)).compactMap { offset in
            guard let date = calendar.date(byAdding: .day, value: offset, to: start) else { return nil }
            return Cell(date: date, week: offset / 7, weekday: offset % 7, sessions: date > today ? nil : byDay[date] ?? 0)
        }
    }

    var totalSessions: Int { cells.reduce(0) { $0 + ($1.sessions ?? 0) } }

    /// Month abbreviation for each week column whose Monday starts a new month (the first column is skipped).
    var monthLabels: [Int: String] {
        var labels: [Int: String] = [:]
        let mondays = cells.filter { $0.weekday == 0 }
        for (previous, monday) in zip(mondays, mondays.dropFirst())
        where !Self.calendar.isDate(previous.date, equalTo: monday.date, toGranularity: .month) {
            labels[monday.week] = monday.date.formatted(.dateTime.month(.abbreviated))
        }
        return labels
    }

    var weekdaySymbols: [String] {
        let symbols = Self.calendar.veryShortStandaloneWeekdaySymbols
        let first = Self.calendar.firstWeekday - 1
        return Array(symbols[first...] + symbols[..<first])
    }
}

/// 7 weekday rows x 25 week columns with month labels on top.
/// A plain stack layout: Charts' ratio-sized RectangleMarks draw nothing on a numeric axis.
private struct OverviewMonthsChart: View {
    let grid: OverviewHeatmapGrid

    private let gap: CGFloat = 3

    var body: some View {
        let labels = grid.monthLabels
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: gap) {
                ForEach(0..<grid.weeks, id: \.self) { week in
                    // minWidth 0 lets a label run past its narrow column without widening it.
                    Text(labels[week] ?? " ")
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                        .fixedSize()
                        .frame(minWidth: 0, maxWidth: .infinity, alignment: .leading)
                }
            }
            HStack(spacing: gap) {
                ForEach(0..<grid.weeks, id: \.self) { week in
                    VStack(spacing: gap) {
                        ForEach(grid.cells.filter { $0.week == week }) { cell in
                            cellView(cell)
                                .aspectRatio(1, contentMode: .fit)
                        }
                    }
                }
            }
        }
    }

    @ViewBuilder
    private func cellView(_ cell: OverviewHeatmapGrid.Cell) -> some View {
        let shape = RoundedRectangle(cornerRadius: 2.5, style: .continuous)
        if let sessions = cell.sessions {
            shape.fill(heatmapStyle(sessions))
        } else {
            shape.strokeBorder(.separator, lineWidth: 1)
        }
    }
}

/// 2 rows x 7 large rounded cells with weekday letters; future days are outlined.
private struct OverviewTwoWeeksGrid: View {
    let grid: OverviewHeatmapGrid

    @ScaledMetric(relativeTo: .body) private var cellHeight = 38

    var body: some View {
        Grid(horizontalSpacing: 6, verticalSpacing: 6) {
            GridRow {
                ForEach(Array(grid.weekdaySymbols.enumerated()), id: \.offset) { _, symbol in
                    Text(symbol)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                        .frame(maxWidth: .infinity)
                }
            }
            ForEach(0..<grid.weeks, id: \.self) { week in
                GridRow {
                    ForEach(grid.cells.filter { $0.week == week }) { cell in
                        cellView(cell)
                            .frame(height: cellHeight)
                    }
                }
            }
        }
    }

    @ViewBuilder
    private func cellView(_ cell: OverviewHeatmapGrid.Cell) -> some View {
        let shape = RoundedRectangle(cornerRadius: 10, style: .continuous)
        if let sessions = cell.sessions {
            shape.fill(heatmapStyle(sessions))
        } else {
            shape.strokeBorder(.separator, lineWidth: 1)
        }
    }
}

#Preview {
    VStack(spacing: 32) {
        OverviewHeatmap(days: SampleData.dailyPractice, period: .sixMonths, streakDays: 6)
        OverviewHeatmap(days: SampleData.dailyPractice, period: .twoWeeks, streakDays: 6)
    }
    .padding()
    .previewEnvironment()
}
