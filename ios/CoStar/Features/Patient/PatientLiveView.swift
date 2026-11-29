// Owned by: Patient agent. Inputs: none (AppRouter, PracticeSession and coStarService from the environment). Back button hidden by RootView.
import SwiftUI

struct PatientLiveView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session

    @State private var tab: LiveTab = .pain
    @State private var isConfirmingEnd = false
    /// Pain tab parts the doctor has asked about; they stay lit for the rest of the session.
    @State private var askedAreas: Set<PainArea> = []
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass
    /// True when the screen is wide enough for Pain and Profile side by side (iPad landscape, 13-inch portrait).
    @State private var hasRoomForColumns = false

    private var showsColumns: Bool { horizontalSizeClass == .regular && hasRoomForColumns }

    private var tabPicker: some View {
        Picker("View", selection: $tab) {
            ForEach(LiveTab.allCases) { tab in
                Text(tab.title).tag(tab)
            }
        }
    }

    var body: some View {
        let patientCase = session.patientCase
        let painTab = PainTab(
            patientCase: patientCase,
            askedAreas: askedAreas,
            currentAreas: session.live?.cue.map { PainArea.areas(of: $0, in: patientCase) } ?? [],
            roleScore: session.live?.roleScore
        )
        ScrollView {
            if showsColumns {
                // Everything at once, so the patient never has to switch tabs during the role-play.
                HStack(alignment: .top, spacing: 24) {
                    VStack(spacing: 16) {
                        PatientPortraitView(patientCase: patientCase, width: 160, height: 200)
                        painTab
                    }
                    ProfileTab(patientCase: patientCase, showsPortrait: false)
                }
                .padding(.horizontal)
                .padding(.bottom)
                .readableWidth(LayoutWidth.wide)
            } else {
                VStack(spacing: 16) {
                    if #available(iOS 27.0, *) {
                        tabPicker.pickerStyle(.tabs)
                    } else {
                        tabPicker.pickerStyle(.segmented)
                    }

                    switch tab {
                    case .pain: painTab
                    case .profile: ProfileTab(patientCase: patientCase)
                    }
                }
                .padding(.horizontal)
                .padding(.bottom)
                .readableWidth()
            }
        }
        .scrollBounceBehavior(.basedOnSize)
        .onGeometryChange(for: Bool.self) { $0.size.width >= 1000 } action: { hasRoomForColumns = $0 }
        .navigationTitle(patientCase.name)
        // On iPad a large title would sit at the window edge, away from the centered column; inline also leaves landscape room for both columns.
        .toolbarTitleDisplayMode(horizontalSizeClass == .regular ? .inline : .large)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button("End", role: .destructive) {
                    isConfirmingEnd = true
                }
                .confirmationDialog("End Session?", isPresented: $isConfirmingEnd, titleVisibility: .visible) {
                    Button("End Session", role: .destructive) {
                        session.live?.endLive()
                        router.follow(.debrief)
                    }
                }
            }
        }
        .safeAreaBar(edge: .bottom) {
            VStack(spacing: 12) {
                CueCard(cue: session.live?.cue, isConnected: session.live?.isConnected ?? true)
                ElapsedTimeLine(seconds: session.elapsedSeconds)
            }
            .padding(.horizontal)
            .readableWidth()
        }
        .onChange(of: session.live?.cue) { _, cue in
            guard let cue else { return }
            askedAreas.formUnion(PainArea.areas(of: cue, in: session.patientCase))
        }
        // A phone that reconnects takes the server's clock.
        .onChange(of: session.live?.liveSeconds) { _, seconds in
            if let seconds { session.elapsedSeconds = seconds }
        }
        .task {
            // Deadline-based ticks so the clock does not drift; the task is cancelled when the screen disappears.
            let clock = ContinuousClock()
            var deadline = clock.now
            while true {
                deadline += .seconds(1)
                do { try await clock.sleep(until: deadline) } catch { return }
                // The doctor phone starts the role-play; until then the clock stays at 00:00.
                if session.live.map({ $0.phase == .live }) ?? true {
                    session.elapsedSeconds += 1
                }
            }
        }
    }
}

private enum LiveTab: String, CaseIterable, Identifiable {
    case pain
    case profile

    var id: Self { self }

    var title: String {
        switch self {
        case .pain: "Pain"
        case .profile: "Profile"
        }
    }
}

/// Grouped content surface for cards on this screen; content, so never glass.
private extension View {
    func liveCard(cornerRadius: CGFloat = 22) -> some View {
        background(Color(.secondarySystemBackground), in: .rect(cornerRadius: cornerRadius))
    }
}

/// Body figure next to two pain facts and the role-play scale; stacked at accessibility text sizes.
/// Facts stay a bit faint until the doctor asks about them, then light up. The pain spot blinks while "Where?" is the cue.
private struct PainTab: View {
    let patientCase: PatientCase
    var askedAreas: Set<PainArea> = []
    /// The areas of the cue on screen now.
    var currentAreas: Set<PainArea> = []
    /// The server's role-play score, 0 to 100; nil until the first patient turn was rated.
    var roleScore: Int?

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(spacing: 12))
            : AnyLayout(HStackLayout(spacing: 12))
        layout {
            PainBodyFigure(
                spot: CGPoint(x: patientCase.painSpot?.x ?? 100, y: patientCase.painSpot?.y ?? 138),
                showsSpot: patientCase.painSpot != nil || patientCase.id == SampleData.thomas.id,
                isSpotBlinking: currentAreas.contains(.location),
                accessibilityDescription: patientCase.painLocation
            )
                .frame(width: 116, height: 290)
                .padding(.vertical, 10)
                .padding(.horizontal, 14)
                .liveCard(cornerRadius: 32)

            VStack(spacing: 10) {
                // The scale takes the third card's place, so only the first two facts are shown.
                ForEach(patientCase.painFacts.prefix(2)) { fact in
                    let area = PainArea(factLabel: fact.label)
                    // A fact without a known area is always lit.
                    let isLit = area.map(askedAreas.contains) ?? true
                    // Only the facts of the cue on screen get the red border and tint.
                    let isCurrent = area.map(currentAreas.contains) ?? false
                    VStack(alignment: .leading, spacing: 4) {
                        Label {
                            Text(fact.label)
                        } icon: {
                            Image(systemName: area?.symbol ?? "info.circle.fill")
                                .foregroundStyle(isLit ? .red : .secondary)
                                .symbolEffect(.bounce, value: isLit)
                        }
                        .font(.headline)
                        .foregroundStyle(.primary.opacity(0.85))
                        Text(fact.value)
                            .font(.title.bold())
                            .monospacedDigit()
                            .opacity(isLit ? 1 : 0.75)
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 14)
                    .liveCard()
                    .background(.red.opacity(isCurrent ? 0.14 : 0), in: .rect(cornerRadius: 22))
                    .overlay {
                        RoundedRectangle(cornerRadius: 22)
                            .strokeBorder(.red.opacity(isCurrent ? 1 : 0), lineWidth: 4)
                    }
                    .scaleEffect(isLit || reduceMotion ? 1 : 0.97)
                    .animation(reduceMotion ? nil : .spring(duration: 0.5, bounce: 0.4), value: isLit)
                    .animation(.easeInOut(duration: 0.3), value: isCurrent)
                    .accessibilityElement(children: .combine)
                }
                RolePlayScale(score: roleScore)
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 14)
                    .liveCard()
            }
        }
        // Lets the fact cards stretch to the figure's height.
        .fixedSize(horizontal: false, vertical: true)
    }
}

/// How well the patient student plays the role: a marker on a bar from red (0) to green (100).
/// The server sends the average of all ratings, so the marker moves slowly.
private struct RolePlayScale: View {
    let score: Int?

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private let barHeight: CGFloat = 14
    private let markerSize: CGFloat = 26

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Label("Role-Play", systemImage: "theatermasks.fill")
                .font(.headline)
                .foregroundStyle(.primary.opacity(0.85))
            Capsule()
                .fill(LinearGradient(colors: [.red, .orange, .yellow, .green], startPoint: .leading, endPoint: .trailing))
                .frame(height: barHeight)
                // Dimmed until the first rating arrives.
                .opacity(score == nil ? 0.35 : 1)
                .frame(height: markerSize)
                .overlay {
                    GeometryReader { proxy in
                        if let score {
                            Circle()
                                .fill(.white)
                                .strokeBorder(.primary.opacity(0.85), lineWidth: 4)
                                .shadow(color: .black.opacity(0.2), radius: 2, y: 1)
                                .frame(width: markerSize, height: markerSize)
                                .offset(x: (proxy.size.width - markerSize) * CGFloat(score) / 100)
                                .transition(.scale.combined(with: .opacity))
                        }
                    }
                }
                .animation(reduceMotion ? nil : .smooth(duration: 0.8), value: score)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Role-play score")
        .accessibilityValue(score.map { "\($0) percent" } ?? "No score yet")
    }
}

/// How to play the patient: the one-word stance, tag chips and the acting cues with their traits.
private struct ProfileTab: View {
    let patientCase: PatientCase
    /// Off in the two-column layout, where the portrait sits above the Pain column.
    var showsPortrait = true

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if showsPortrait {
                PatientPortraitView(patientCase: patientCase, width: 160, height: 200)
                    .frame(maxWidth: .infinity)
            }

            VStack(alignment: .leading, spacing: 2) {
                Text("Play as")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                Text(patientCase.playAs)
                    .font(.largeTitle.weight(.heavy))
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 20)
            .padding(.vertical, 18)
            .liveCard(cornerRadius: 26)
            .accessibilityElement(children: .combine)

            TagFlowLayout(spacing: 8) {
                ForEach(patientCase.profileTags, id: \.self) { tag in
                    Text(tag)
                        .font(.callout.weight(.semibold))
                        .padding(.horizontal, 14)
                        .padding(.vertical, 9)
                        .background(.fill.tertiary, in: .capsule)
                }
            }

            VStack(alignment: .leading, spacing: 8) {
                Text("How to Act")
                    .font(.footnote.weight(.semibold))
                    .foregroundStyle(.secondary)
                    .accessibilityAddTraits(.isHeader)
                ForEach(patientCase.howToAct) { cue in
                    HStack(alignment: .firstTextBaseline, spacing: 10) {
                        Text(cue.behaviour)
                            .font(.callout.weight(.semibold))
                        Spacer(minLength: 0)
                        Text(cue.trait?.displayName ?? "")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    .accessibilityElement(children: .combine)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 18)
            .padding(.vertical, 12)
            .liveCard(cornerRadius: 24)
        }
    }
}

/// The screen's one strong element: an inverted card with the doctor's topic, its icon and the whispered answer keyword.
private struct CueCard: View {
    let cue: LiveCue?
    var isConnected = true

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @ScaledMetric(relativeTo: .largeTitle) private var keywordSize: CGFloat = 36
    @ScaledMetric(relativeTo: .largeTitle) private var iconSize: CGFloat = 46

    var body: some View {
        HStack(alignment: .center, spacing: 14) {
            VStack(alignment: .leading, spacing: 8) {
                Label(cue?.topic ?? "Cues", systemImage: "ear")
                    .font(.title3.weight(.bold))
                    .opacity(0.9)
                Text(keyword)
                    .font(.system(size: keywordSize, weight: .heavy))
                    .lineLimit(3)
                    .minimumScaleFactor(0.6)
            }
            .frame(maxWidth: .infinity, alignment: .leading)

            let icon = cue.map { CueSymbol.name(for: $0.topic) } ?? "ear"
            Group {
                if CueSymbol.isEmoji(icon) {
                    Text(icon)
                        .font(.system(size: iconSize))
                        .transition(.scale.combined(with: .opacity))
                } else {
                    Image(systemName: icon)
                        .font(.system(size: iconSize, weight: .semibold))
                        .contentTransition(.symbolEffect(.replace))
                        .symbolEffect(.bounce, value: cue)
                        // Gently pulses while waiting for the doctor's next question.
                        .symbolEffect(.pulse, isActive: cue == nil)
                }
            }
            .frame(width: iconSize * 1.2, height: iconSize * 1.2)
            .accessibilityHidden(true)
        }
        .contentTransition(.opacity)
        .animation(reduceMotion ? nil : .smooth, value: cue)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 22)
        .padding(.top, 18)
        .padding(.bottom, 22)
        .foregroundStyle(Color(.systemBackground))
        .background(Color.primary, in: .rect(cornerRadius: 30))
        .dynamicTypeSize(...DynamicTypeSize.accessibility2)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.updatesFrequently)
        .onChange(of: cue) { _, newValue in
            // SwiftUI has no live-region modifier, so new cues are announced explicitly.
            guard let newValue else { return }
            AccessibilityNotification.Announcement("\(newValue.topic): \(newValue.keyword)").post()
        }
    }

    /// At most five words, so the cue can be read at a glance.
    private var keyword: String {
        guard let cue else { return isConnected ? "Listening…" : "Reconnecting…" }
        return cue.keyword.split(separator: " ").prefix(5).joined(separator: " ")
    }
}

/// Red live dot and the running session clock.
private struct ElapsedTimeLine: View {
    let seconds: Int

    @ScaledMetric(relativeTo: .largeTitle) private var timeSize: CGFloat = 34

    var body: some View {
        HStack(spacing: 10) {
            LiveDot()
            Text(ElapsedTime.format(seconds))
                .font(.system(size: timeSize, weight: .semibold))
                .monospacedDigit()
                .contentTransition(.numericText(value: Double(seconds)))
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Live, elapsed time")
        .accessibilityValue(Duration.seconds(seconds).formatted(.units(allowed: [.minutes, .seconds], width: .wide)))
    }
}

/// Picks an SF Symbol for a cue topic. Topics are catalog labels ("Medication") or free LLM labels ("Current medicines"),
/// so the topic is matched by word parts; the first match wins.
enum CueSymbol {
    private static let rules: [(parts: [String], symbol: String)] = [
        // SF Symbols has no cigarette, so smoking uses the emoji.
        (["smok", "cigar"], "🚬"),
        (["took anything", "medic", "tablet", "pill", "drug"], "pills.fill"),
        (["heartburn"], "flame.fill"),
        (["palpitation"], "waveform.path.ecg"),
        (["breath", "lying", "cough", "lung"], "lungs.fill"),
        (["why now", "reason"], "questionmark.bubble.fill"),
        (["where", "location"], "scope"),
        (["spread", "radiat"], "arrow.up.and.down.and.arrow.left.and.right"),
        (["how bad", "severity", "pain now", "scale"], "gauge.with.dots.needle.67percent"),
        (["since", "how long", "how often", "when", "start"], "clock.fill"),
        (["trigger", "worse", "better", "stairs"], "figure.stairs"),
        (["fitness", "sport", "exercise"], "figure.run"),
        (["legs", "swell"], "figure.walk"),
        (["pain", "feels"], "bolt.heart.fill"),
        (["family", "father", "mother"], "figure.2.and.child.holdinghands"),
        (["home", "live", "wife"], "house.fill"),
        (["came with", "arriv"], "car.fill"),
        (["job", "work", "occupation"], "briefcase.fill"),
        (["stress"], "tornado"),
        (["alcohol", "drink", "beer"], "wineglass.fill"),
        (["caffeine", "coffee", "tea"], "cup.and.saucer.fill"),
        (["condition", "illness", "blood pressure", "heart test"], "heart.text.square.fill"),
        (["allerg"], "allergens.fill"),
        (["operation", "hospital", "surgery"], "cross.case.fill"),
        (["worr", "afraid", "concern"], "exclamationmark.bubble.fill"),
        (["mood", "feeling low", "depress"], "cloud.rain.fill"),
        (["name", "age", "birth"], "person.text.rectangle.fill"),
        (["meal", "food", "eat", "diet"], "fork.knife"),
        (["sick", "dizzy", "nausea"], "face.dashed"),
        (["sleep"], "bed.double.fill"),
        (["weight", "height"], "scalemass.fill"),
        (["travel"], "airplane"),
        (["own idea", "cause", "think"], "lightbulb.fill"),
        (["general", "fever", "appetite"], "thermometer.medium"),
        (["bowel", "urine"], "toilet.fill"),
    ]

    /// An SF Symbol name, or an emoji where SF Symbols has no fitting icon.
    static func name(for topic: String) -> String {
        rules.first { matches(topic, $0.parts) }?.symbol ?? "text.bubble.fill"
    }

    static func isEmoji(_ icon: String) -> Bool {
        !icon.allSatisfy(\.isASCII)
    }

    /// True when a part starts a word of the topic, so "tea" matches "Tea, coffee" but not "Steady".
    static func matches(_ topic: String, _ parts: [String]) -> Bool {
        let words = " " + topic.lowercased().map { $0.isLetter ? $0 : " " }.map(String.init).joined()
        return parts.contains { words.contains(" " + $0) }
    }
}

/// The parts of the Pain tab that light up once the doctor asks about them.
enum PainArea: Hashable {
    case location, since, severity, trigger

    /// The area a cue topic asks about, e.g. "Where?" → location; nil for topics outside the Pain tab.
    init?(topic: String) {
        func has(_ parts: String...) -> Bool { CueSymbol.matches(topic, parts) }
        if has("where", "location", "spread", "radiat") { self = .location }
        else if has("since", "how long", "how often", "when", "start", "duration") { self = .since }
        else if has("how bad", "severity", "pain now", "scale") { self = .severity }
        else if has("trigger", "worse", "better", "stairs") { self = .trigger }
        else { return nil }
    }

    /// The areas a cue touches: the one its topic asks about, plus every fact whose value the answer names
    /// ("2 weeks, stairs" → since and trigger).
    static func areas(of cue: LiveCue, in patientCase: PatientCase) -> Set<PainArea> {
        var areas = Set([PainArea(topic: cue.topic)].compactMap { $0 })
        let answer = cue.keyword.lowercased()
        for fact in patientCase.painFacts where answer.contains(fact.value.lowercased()) {
            if let area = PainArea(factLabel: fact.label) { areas.insert(area) }
        }
        return areas
    }

    /// The area of a pain fact card by its label ("Since", "Pain", "Trigger").
    init?(factLabel: String) {
        switch factLabel.lowercased() {
        case "since": self = .since
        case "pain": self = .severity
        case "trigger": self = .trigger
        default: return nil
        }
    }

    var symbol: String {
        switch self {
        case .location: "scope"
        case .since: "clock.fill"
        case .severity: "gauge.with.dots.needle.67percent"
        case .trigger: "figure.stairs"
        }
    }
}

#Preview {
    NavigationStack {
        PatientLiveView()
    }
    .previewEnvironment(role: .patient, partner: .partner, elapsedSeconds: SampleData.previewLiveElapsedSeconds)
}
