// Owned by: Overview agent. Inputs: none (AppRouter and coStarService from the environment). Stack root.
import SwiftUI

struct OverviewView: View {
    @Environment(\.coStarService) private var service
    @Environment(AppRouter.self) private var router

    @State private var content: OverviewContent?
    @State private var loadFailed = false
    @State private var period: PeriodKind = .sixMonths
    @State private var showsProfile = false
    @State private var showsPersonaPicker = false
    @AppStorage("practiceCaseID") private var selectedCaseID = ""
    @State private var scrollOffset: CGFloat = 0
    @State private var containerWidth: CGFloat = 0
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass

    private var isRegular: Bool { horizontalSizeClass == .regular }
    // iPad landscape and 13" portrait fit two columns; 11" portrait and split windows do not.
    private var usesTwoColumns: Bool { isRegular && containerWidth >= 900 }

    var body: some View {
        Group {
            if let content {
                loaded(content)
            } else if loadFailed {
                ContentUnavailableView {
                    Label("Couldn't Load Overview", systemImage: "exclamationmark.triangle")
                } description: {
                    Text("Check your connection and try again.")
                } actions: {
                    Button("Try Again") {
                        Task { await load() }
                    }
                }
            } else {
                ProgressView()
            }
        }
        .background {
            GeometryReader { geometry in
                ZStack(alignment: .top) {
                    Color(.systemBackground)
                    Image("HandImage")
                        .resizable()
                        .scaledToFill()
                        // Taller on iPad so the wide crop still shows both hands instead of a thin band.
                        .frame(width: geometry.size.width, height: min(geometry.size.width, isRegular ? 560 : 420))
                        .clipped()
                        .mask {
                            LinearGradient(
                                stops: [
                                    .init(color: .black.opacity(0.85), location: 0),
                                    .init(color: .black.opacity(0.65), location: 0.35),
                                    .init(color: .black.opacity(0.15), location: 0.75),
                                    .init(color: .clear, location: 1)
                                ],
                                startPoint: .top,
                                endPoint: .bottom
                            )
                        }
                        .offset(y: -scrollOffset)
                }
                .ignoresSafeArea()
            }
            .accessibilityHidden(true)
        }
        .navigationTitle("Overview")
        // On iPad the system large title sits at the window edge; the content column draws its own (inlineTitle) instead.
        .toolbarTitleDisplayMode(isRegular ? .inline : .large)
        .toolbar(removing: isRegular ? .title : nil)
        .toolbarBackground(.hidden, for: .navigationBar)
        .toolbar {
            ToolbarItem(placement: .topBarLeading) {
                Button("Change Persona", systemImage: "person.2") {
                    showsPersonaPicker = true
                }
                .disabled(content == nil)
            }
            ToolbarItem(placement: .topBarTrailing) {
                Button("Profile", systemImage: "person.crop.circle") {
                    showsProfile = true
                }
            }
        }
        .sheet(isPresented: $showsProfile) {
            OverviewProfileSheet()
        }
        .sheet(isPresented: $showsPersonaPicker) {
            if let content {
                PersonaPickerView(cases: content.cases, selectedID: selectedCase(in: content).id) { patientCase in
                    selectedCaseID = patientCase.id
                }
            }
        }
        .task { await load() }
    }

    private func loaded(_ content: OverviewContent) -> some View {
        Group {
            if usesTwoColumns {
                twoColumns(content)
            } else {
                singleColumn(content)
            }
        }
        .onScrollGeometryChange(for: CGFloat.self) { geometry in
            geometry.contentOffset.y + geometry.contentInsets.top
        } action: { _, offset in
            scrollOffset = offset
        }
        .safeAreaBar(edge: .bottom) {
            OverviewStartBar(patientCase: selectedCase(in: content))
        }
        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { containerWidth = $0 }
    }

    /// iPhone, and on iPad a centered column so heatmap cells and rows keep their iPhone proportions.
    private func singleColumn(_ content: OverviewContent) -> some View {
        List {
            if isRegular {
                inlineTitle
                    .listRowSeparator(.hidden)
                    .listRowBackground(Color.clear)
            }
            OverviewProgressSummary(overview: content.overview, period: $period)
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
            nextPractice(content)
                .padding(.vertical, 12)
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
            sessionsLabel
                .listRowBackground(Color.clear)
            ForEach(doctorSessions(in: content)) { session in
                OverviewSessionLink(session: session)
                    .listRowBackground(Color.clear)
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        // Margins instead of a frame so the whole window still scrolls; nil keeps the iPhone default.
        .contentMargins(.horizontal, isRegular ? max(20, (containerWidth - 700) / 2) : nil, for: .scrollContent)
    }

    /// Wide iPad windows: progress on the left, what to do next on the right.
    private func twoColumns(_ content: OverviewContent) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 8) {
                inlineTitle
                HStack(alignment: .top, spacing: 48) {
                    OverviewProgressSummary(overview: content.overview, period: $period)
                        .frame(maxWidth: .infinity)
                    VStack(alignment: .leading, spacing: 0) {
                        nextPractice(content)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        sessionsLabel
                            .padding(.bottom, 8)
                        ForEach(doctorSessions(in: content)) { session in
                            Divider()
                            // Outside a List the link has no row chrome, so it draws its own chevron.
                            NavigationLink(value: Route.feedback(session.id)) {
                                HStack(spacing: 12) {
                                    OverviewSessionRow(session: session)
                                    Image(systemName: "chevron.forward")
                                        .font(.footnote.weight(.semibold))
                                        .foregroundStyle(.tertiary)
                                        .accessibilityHidden(true)
                                }
                                .padding(.vertical, 10)
                                .contentShape(.rect)
                            }
                            .buttonStyle(.plain)
                        }
                    }
                    .frame(maxWidth: .infinity)
                }
            }
            .padding(.horizontal, 24)
            .padding(.vertical, 8)
            .readableWidth(LayoutWidth.wide)
        }
    }

    /// iPad stand-in for the large title, aligned with the content column and scrolling with it.
    private var inlineTitle: some View {
        Text("Overview")
            .font(.largeTitle.bold())
            .accessibilityAddTraits(.isHeader)
    }

    private func nextPractice(_ content: OverviewContent) -> some View {
        HStack(spacing: 16) {
            PatientPortraitView(patientCase: selectedCase(in: content), width: 72, height: 90)
            VStack(alignment: .leading, spacing: 5) {
                Text("Next Practice")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Text(selectedCase(in: content).title)
                    .font(.headline)
                Text(selectedCase(in: content).chiefComplaint)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                Button("Change Persona", systemImage: "person.2") {
                    showsPersonaPicker = true
                }
                .font(.subheadline)
                .buttonStyle(.borderless)
                .padding(.top, 4)
            }
        }
    }

    private var sessionsLabel: some View {
        ListSectionLabel(title: "Your sessions as doctor") {
            // A route, not navigationDestination(isPresented:), which swallowed the rows' value links.
            Button("See All") { router.push(.allSessions) }
                .font(.subheadline)
                .buttonStyle(.borderless)
        }
    }

    private func doctorSessions(in content: OverviewContent) -> [SessionSummary] {
        Array(content.sessions.filter { $0.role == .doctor }.prefix(3))
    }

    private func selectedCase(in content: OverviewContent) -> PatientCase {
        content.cases.first { $0.id == selectedCaseID } ?? content.patientCase
    }

    private func load() async {
        loadFailed = false
        do {
            async let overview = service.overview()
            async let sessions = service.sessions()
            async let patientCase = service.practiceCase()
            async let cases = service.practiceCases()
            content = try await OverviewContent(overview: overview, sessions: sessions, patientCase: patientCase, cases: cases)
        } catch {
            loadFailed = true
        }
    }
}

/// Everything the screen needs, loaded together so the screen never shows half its data.
private struct OverviewContent {
    let overview: Overview
    let sessions: [SessionSummary]
    let patientCase: PatientCase
    let cases: [PatientCase]
}

/// Score, period picker, heatmap and category chips form one block.
private struct OverviewProgressSummary: View {
    let overview: Overview
    @Binding var period: PeriodKind
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            OverviewScoreHeader(lastScore: overview.lastScore, maxScore: overview.maxScore, period: overview.period(period))
            HStack {
                Picker("Period", selection: $period) {
                    ForEach(PeriodKind.allCases) { kind in
                        Text(kind.overviewTitle).tag(kind)
                    }
                }
                .pickerStyle(.segmented)
                .fixedSize()
                Spacer()
                Text("\(overview.streakDays)-day streak")
                    .font(.footnote.weight(.semibold))
                    .monospacedDigit()
            }
            OverviewHeatmap(days: overview.dailyPractice, period: period, streakDays: overview.streakDays)
            if let deltas = overview.period(period)?.deltas {
                OverviewDeltaChips(deltas: deltas)
            }
        }
        .padding(.vertical, 4)
        .animation(reduceMotion ? nil : .default, value: period)
    }
}

/// Floating Patient / Doctor buttons; equal size, Doctor is the single prominent action.
private struct OverviewStartBar: View {
    let patientCase: PatientCase
    @Environment(AppRouter.self) private var router
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @State private var isChoosingPartner = false

    var body: some View {
        // Side by side does not fit at accessibility text sizes.
        let layout = dynamicTypeSize.isAccessibilitySize ? AnyLayout(VStackLayout(spacing: 12)) : AnyLayout(HStackLayout(spacing: 12))
        GlassEffectContainer {
            layout {
                Button {
                    router.startPatientJourney(with: patientCase)
                } label: {
                    Label("Patient", systemImage: "person").frame(maxWidth: .infinity)
                }
                .buttonStyle(.glass)

                Button {
                    isChoosingPartner = true
                } label: {
                    Label("Doctor", systemImage: "stethoscope").frame(maxWidth: .infinity)
                }
                .primaryActionStyle()
                .confirmationDialog("Start as Doctor", isPresented: $isChoosingPartner, titleVisibility: .visible) {
                    ForEach(PartnerKind.allCases, id: \.self) { partner in
                        Button(partner.overviewTitle) {
                            router.startDoctorJourney(partner: partner, with: patientCase)
                        }
                    }
                }
            }
            .controlSize(.large)
            .buttonBorderShape(.capsule)
        }
        .padding(.horizontal)
        // Keeps the two buttons thumb-sized on iPad; narrower than any portrait iPhone, so a no-op there.
        .readableWidth(560)
    }
}

// Model display names are sentence case; buttons and segments need title case.
extension PeriodKind {
    var overviewTitle: String {
        switch self {
        case .twoWeeks: "2 Weeks"
        case .sixMonths: "6 Months"
        }
    }
}

extension PartnerKind {
    var overviewTitle: String {
        switch self {
        case .ai: "AI Patient"
        case .partner: "Partner · Scan Code"
        }
    }
}

#Preview {
    NavigationStack {
        OverviewView()
    }
    .previewEnvironment()
}
