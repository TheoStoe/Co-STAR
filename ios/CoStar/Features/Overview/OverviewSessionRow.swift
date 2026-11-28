import SwiftUI

/// A session row that opens its feedback; the value link appends `.feedback` to the router's path like `router.push`.
struct OverviewSessionLink: View {
    let session: SessionSummary

    var body: some View {
        NavigationLink(value: Route.feedback(session.id)) {
            OverviewSessionRow(session: session)
        }
    }
}

private struct OverviewSessionRow: View {
    let session: SessionSummary

    @ScaledMetric(relativeTo: .body) private var iconSize = 38

    var body: some View {
        HStack(spacing: 12) {
            roleIcon
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 6) {
                    Text(session.title)
                        .font(.headline)
                    Text(session.role.displayName)
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.secondary)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 2)
                        .background(.fill.tertiary, in: .capsule)
                }
                Text(session.subtitle)
                    .font(.subheadline)
                    .foregroundStyle(session.isSubtitleHighlighted ? .primary : .secondary)
            }
            Spacer(minLength: 8)
            VStack(alignment: .trailing, spacing: 2) {
                Text("\(session.points) \(Text("pts").foregroundStyle(.secondary).fontWeight(.medium))")
                    .font(.headline)
                    .monospacedDigit()
                Text(session.dateLabel)
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(session.title), played as \(session.role.displayName)")
        .accessibilityValue("\(session.subtitle), \(session.points) points, \(session.dateLabel)")
    }

    /// Doctor sessions get a filled circle, patient sessions a soft one.
    private var roleIcon: some View {
        let isDoctor = session.role == .doctor
        return Image(systemName: isDoctor ? "stethoscope" : "person")
            .font(.body.weight(.semibold))
            .foregroundStyle(isDoctor ? AnyShapeStyle(.background) : AnyShapeStyle(.primary))
            .frame(width: iconSize, height: iconSize)
            .background(isDoctor ? AnyShapeStyle(.primary) : AnyShapeStyle(.fill.tertiary), in: .circle)
    }
}

/// "See All": every past session.
struct OverviewAllSessionsView: View {
    @Environment(\.coStarService) private var service
    @State private var sessions: [SessionSummary]?

    var body: some View {
        List(sessions ?? []) { session in
            OverviewSessionLink(session: session)
        }
        .listStyle(.insetGrouped)
        .overlay {
            if sessions == nil {
                ProgressView()
            } else if sessions?.isEmpty == true {
                ContentUnavailableView("No Sessions Yet", systemImage: "list.bullet", description: Text("Finished sessions appear here."))
            }
        }
        .navigationTitle("Sessions")
        .task { sessions = (try? await service.sessions()) ?? [] }
    }
}

#Preview("Sessions") {
    NavigationStack {
        OverviewAllSessionsView()
    }
    .previewEnvironment()
}
