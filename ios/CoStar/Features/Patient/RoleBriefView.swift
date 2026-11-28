// Owned by: Patient agent. Inputs: none (AppRouter and PracticeSession from the environment).
import SwiftUI

struct RoleBriefView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass
    @State private var listWidth: CGFloat = 0

    /// On iPad the rows form a centered readable column; the list itself stays full width so the bar's scroll edge effect spans the screen.
    private var sideMargin: CGFloat? {
        guard horizontalSizeClass == .regular, listWidth > LayoutWidth.readable else { return nil }
        return (listWidth - LayoutWidth.readable) / 2
    }

    var body: some View {
        @Bindable var session = session
        let patientCase = session.patientCase
        List {
            RoleBriefHeader(patientCase: patientCase)
                .listRowSeparator(.hidden)
            ListSectionLabel("Background")
            ForEach(patientCase.background) { fact in
                LabeledContent(fact.label, value: fact.value)
            }
            ListSectionLabel("How to Act")
            ForEach(patientCase.howToAct) { cue in
                ActingCueRow(cue: cue)
            }
        }
        // One white page with hairline rows, like the other session screens.
        .listStyle(.plain)
        .contentMargins(.horizontal, sideMargin, for: .scrollContent)
        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { listWidth = $0 }
        .navigationTitle("Your Role")
        .toolbarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                // Whether answer keywords are whispered via AirPods during the live session; off = on screen only.
                Toggle(isOn: $session.whispersCues) {
                    Label("AirPods Cues", systemImage: session.whispersCues ? "headphones" : "headphones.slash")
                }
                .toggleStyle(.button)
                .contentTransition(.symbolEffect(.replace))
                .accessibilityValue(session.whispersCues ? "On" : "Off")
            }
        }
        .safeAreaBar(edge: .bottom) {
            Button {
                router.push(.pairShowCode)
            } label: {
                Text("Ready")
                    .frame(maxWidth: .infinity)
            }
            .primaryActionStyle()
            .buttonBorderShape(.capsule)
            .controlSize(.large)
            // No 800 pt wide button on iPad; a no-op on iPhone.
            .readableWidth(520)
            .padding(.horizontal)
        }
    }
}

/// Painted portrait next to the name and the key facts; stacks vertically at accessibility text sizes.
private struct RoleBriefHeader: View {
    let patientCase: PatientCase

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 16))
            : AnyLayout(HStackLayout(alignment: .top, spacing: 16))
        layout {
            PatientPortraitView(patientCase: patientCase)
                .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: 8) {
                Text(patientCase.title)
                    .font(.largeTitle.bold())
                    .accessibilityAddTraits(.isHeader)
                Group {
                    HStack(spacing: 8) {
                        Circle()
                            .fill(.red)
                            .frame(width: 8, height: 8)
                        Text(patientCase.chiefComplaint)
                    }
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel("Chief complaint: \(patientCase.chiefComplaint)")
                    ForEach(patientCase.keyFacts, id: \.self) { fact in
                        Text(fact)
                    }
                    Text(patientCase.playAs)
                }
                .font(.headline)
            }
        }
        .padding(.vertical, 4)
    }
}

/// An acting instruction with its Big Five trait as trailing secondary text, e.g. "Openness · Low".
private struct ActingCueRow: View {
    let cue: ActingCue

    var body: some View {
        if let trait = cue.trait {
            LabeledContent {
                Text(traitText(for: trait))
                    .font(.subheadline)
            } label: {
                Text(cue.behaviour)
            }
        } else {
            Text(cue.behaviour)
        }
    }

    private func traitText(for trait: BigFiveTrait) -> String {
        if cue.isHidden { return "\(trait.displayName) · Hidden" }
        guard let level = cue.level else { return trait.displayName }
        return "\(trait.displayName) · \(level.displayName)"
    }
}

#Preview {
    NavigationStack {
        RoleBriefView()
    }
    .previewEnvironment(role: .patient, partner: .partner)
}
