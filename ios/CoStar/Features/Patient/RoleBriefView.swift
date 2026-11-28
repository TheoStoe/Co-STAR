// Owned by: Patient agent. Inputs: none (AppRouter and PracticeSession from the environment).
import SwiftUI

struct RoleBriefView: View {
    @Environment(AppRouter.self) private var router
    @Environment(PracticeSession.self) private var session

    /// Whether answer keywords are whispered via AirPods during the live session; local until the service supports it.
    @State private var whisperedCues = true

    var body: some View {
        let patientCase = session.patientCase
        List {
            Section {
                RoleBriefHeader(patientCase: patientCase)
                    .listRowInsets(EdgeInsets())
                    .listRowBackground(Color.clear)
            }
            Section("Background") {
                ForEach(patientCase.background) { fact in
                    LabeledContent(fact.label, value: fact.value)
                }
            }
            Section("How to Act") {
                ForEach(patientCase.howToAct) { cue in
                    ActingCueRow(cue: cue)
                }
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle("Your Role")
        .toolbarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Toggle(isOn: $whisperedCues) {
                    Label("AirPods Cues", systemImage: whisperedCues ? "headphones" : "headphones.slash")
                }
                .toggleStyle(.button)
                .contentTransition(.symbolEffect(.replace))
                .accessibilityValue(whisperedCues ? "On" : "Off")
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
            .padding(.horizontal)
        }
    }
}

/// Photo placeholder next to the name and the key facts; stacks vertically at accessibility text sizes.
private struct RoleBriefHeader: View {
    let patientCase: PatientCase

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 16))
            : AnyLayout(HStackLayout(alignment: .top, spacing: 16))
        layout {
            RoundedRectangle(cornerRadius: 26)
                .fill(.fill.tertiary)
                .frame(width: 120, height: 150)
                .overlay {
                    Image(systemName: "photo")
                        .font(.title)
                        .foregroundStyle(.tertiary)
                }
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
