import SwiftUI

extension View {
    /// The screen's single prominent glass button. The monochrome AccentColor turns white in dark mode,
    /// so the label inverts against the tint to stay readable in both modes.
    func primaryActionStyle() -> some View {
        modifier(PrimaryActionStyle())
    }
}

private struct PrimaryActionStyle: ViewModifier {
    // Read outside the button: inside the glass, `.background` resolves to a dimmed grey.
    @Environment(\.colorScheme) private var colorScheme

    func body(content: Content) -> some View {
        content
            .buttonStyle(.glassProminent)
            .foregroundStyle(colorScheme == .dark ? Color.black : Color.white)
    }
}
