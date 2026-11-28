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

struct OverviewSessionRow: View {
    let session: SessionSummary

    @ScaledMetric(relativeTo: .body) private var portraitWidth = 40

    var body: some View {
        HStack(spacing: 12) {
            PatientPortraitView(portraitPath: session.portraitPath, initials: session.initials, name: session.patientName,
                                width: portraitWidth, height: portraitWidth * 1.25, cornerRadius: 10)
            VStack(alignment: .leading, spacing: 2) {
                Text(session.title)
                    .font(.headline)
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
}

/// "See All": every past session.
/// Doctor sessions by default; the toggle adds the sessions played as patient in their own section.
struct OverviewAllSessionsView: View {
    @Environment(\.coStarService) private var service
    @State private var sessions: [SessionSummary]?
    @State private var showsPatientSessions = false

    var body: some View {
        List {
            Toggle("Show sessions as patient", isOn: $showsPatientSessions)
            section("As doctor", role: .doctor)
            if showsPatientSessions {
                section("As patient", role: .patient)
            }
        }
        .listStyle(.plain)
        // Rows stay readable on iPad instead of spreading points and dates to the far edge.
        .readableWidth()
        .overlay {
            if sessions == nil {
                LogoPlanetLoader(size: 64)
            } else if sessions?.isEmpty == true {
                ContentUnavailableView("No Sessions Yet", systemImage: "list.bullet", description: Text("Finished sessions appear here."))
            }
        }
        .navigationTitle("Sessions")
        .task { sessions = (try? await service.sessions()) ?? [] }
    }

    @ViewBuilder
    private func section(_ title: String, role: Role) -> some View {
        let rows = (sessions ?? []).filter { $0.role == role }
        if !rows.isEmpty {
            Section(title) {
                ForEach(rows) { session in
                    OverviewSessionLink(session: session)
                }
            }
        }
    }
}

#Preview("Sessions") {
    NavigationStack {
        OverviewAllSessionsView()
    }
    .previewEnvironment()
}
