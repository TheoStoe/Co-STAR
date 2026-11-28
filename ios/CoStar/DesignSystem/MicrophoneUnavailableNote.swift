import SwiftUI

/// Shown on the recording phone when there is no microphone access: the session goes on, but nothing is heard.
struct MicrophoneUnavailableNote: View {
    var body: some View {
        Label("Microphone Off · Allow Access in Settings", systemImage: "mic.slash")
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(.secondary)
            .multilineTextAlignment(.center)
    }
}

#Preview {
    MicrophoneUnavailableNote()
}
