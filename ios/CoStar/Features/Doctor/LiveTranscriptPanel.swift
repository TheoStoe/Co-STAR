import SwiftUI

/// The running conversation on the doctor's live screen: newest turn at the bottom, older turns dissolving at the top.
struct LiveTranscriptPanel: View {
    let turns: [TranscriptTurn]
    let patientName: String

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var position = ScrollPosition(edge: .bottom)
    /// New turns are followed only while the reader is at the bottom; scrolling up to read pauses it.
    @State private var isAtBottom = true
    @State private var isUserScrolling = false

    private let fadeHeight: CGFloat = 48

    var body: some View {
        ScrollView {
            VStack(spacing: 12) {
                ForEach(turns) { turn in
                    TranscriptBubble(turn: turn, speakerName: turn.speaker == .patient ? patientName : turn.speaker.displayName)
                        .transition(insertion(for: turn))
                }
            }
            .animation(reduceMotion ? .easeInOut(duration: 0.2) : .smooth(duration: 0.35), value: turns)
        }
        .scrollPosition($position)
        // Starts at the newest turn and keeps a short transcript at the bottom; growth is followed by hand below.
        .defaultScrollAnchor(.bottom, for: .initialOffset)
        .defaultScrollAnchor(.bottom, for: .alignment)
        // The oldest turn can still scroll out from under the fade.
        .contentMargins(.top, fadeHeight, for: .scrollContent)
        .contentMargins(.bottom, 4, for: .scrollContent)
        .onScrollGeometryChange(for: Bool.self) { geometry in
            geometry.visibleRect.maxY - geometry.contentInsets.bottom >= geometry.contentSize.height - 24
        } action: { _, atBottom in
            // Only the reader's own scrolling pauses following; growing content or our animated scroll must not.
            if atBottom || isUserScrolling { isAtBottom = atBottom }
        }
        .onScrollPhaseChange { _, phase in
            isUserScrolling = phase == .interacting || phase == .decelerating
        }
        .onChange(of: turns) {
            guard isAtBottom else { return }
            withAnimation(reduceMotion ? nil : .smooth(duration: 0.35)) { position.scrollTo(edge: .bottom) }
        }
        .mask {
            VStack(spacing: 0) {
                LinearGradient(colors: [.clear, .black], startPoint: .top, endPoint: .bottom)
                    .frame(height: fadeHeight)
                Color.black
            }
        }
        .overlay(alignment: .bottomTrailing) {
            if !isAtBottom {
                JumpToLatestButton {
                    withAnimation(reduceMotion ? nil : .smooth(duration: 0.35)) { position.scrollTo(edge: .bottom) }
                }
                .padding(8)
                .transition(.opacity)
            }
        }
        .animation(.easeInOut(duration: 0.2), value: isAtBottom)
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Transcript")
    }

    /// Bubbles grow out of their speaker's side; Reduce Motion keeps only the fade.
    private func insertion(for turn: TranscriptTurn) -> AnyTransition {
        guard !reduceMotion else { return .opacity }
        let anchor: UnitPoint = turn.speaker == .doctor ? .bottomTrailing : .bottomLeading
        return .asymmetric(insertion: .scale(scale: 0.9, anchor: anchor).combined(with: .opacity), removal: .opacity)
    }
}

/// Shown while the reader has scrolled up, so following can resume with one tap.
private struct JumpToLatestButton: View {
    let action: () -> Void

    var body: some View {
        Button("Jump to Latest", systemImage: "arrow.down", action: action)
            .labelStyle(.iconOnly)
            .buttonStyle(.glass)
            .buttonBorderShape(.circle)
    }
}

/// "Transcript" with a chevron that folds the panel; it stays in one place so the thumb finds it in both states.
struct TranscriptToggle: View {
    @Binding var isOpen: Bool

    var body: some View {
        Button {
            isOpen.toggle()
        } label: {
            HStack(spacing: 6) {
                Text("Transcript")
                Image(systemName: "chevron.up")
                    .font(.footnote.weight(.bold))
                    .rotationEffect(.degrees(isOpen ? 180 : 0))
            }
            .font(.subheadline.weight(.semibold))
        }
        .buttonStyle(.glass)
        .buttonBorderShape(.capsule)
        .accessibilityLabel("Transcript")
        .accessibilityValue(isOpen ? "Expanded" : "Collapsed")
        .accessibilityHint(isOpen ? "Hides the live transcript." : "Shows the live transcript.")
    }
}

/// The quiet line an open panel shows before anyone has spoken.
struct TranscriptPlaceholder: View {
    var body: some View {
        Text("The conversation appears here as you talk.")
            .font(.footnote)
            .foregroundStyle(.secondary)
            .multilineTextAlignment(.center)
    }
}

#Preview {
    @Previewable @State var isOpen = true
    VStack(spacing: 16) {
        if isOpen {
            LiveTranscriptPanel(turns: SampleData.thomasTranscript, patientName: SampleData.thomas.name)
        } else {
            Spacer()
        }
        TranscriptToggle(isOpen: $isOpen)
    }
    .padding()
}
