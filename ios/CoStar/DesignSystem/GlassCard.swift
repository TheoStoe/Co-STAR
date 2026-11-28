import SwiftUI

extension View {
    /// A Liquid Glass content card (product exception to hig-notes §2). The prominent variant is glass tinted
    /// with the monochrome primary colour, so its label inverts to stay readable in both modes.
    func glassCard(prominent: Bool = false, cornerRadius: CGFloat = 22) -> some View {
        modifier(GlassCard(isProminent: prominent, cornerRadius: cornerRadius))
    }
}

private struct GlassCard: ViewModifier {
    let isProminent: Bool
    let cornerRadius: CGFloat
    // Read outside the glass: inside it, `.background` resolves to a dimmed grey (see PrimaryActionStyle).
    @Environment(\.colorScheme) private var colorScheme

    func body(content: Content) -> some View {
        content
            .foregroundStyle(isProminent ? (colorScheme == .dark ? Color.black : Color.white) : Color.primary)
            .glassEffect(isProminent ? .regular.tint(.primary) : .regular, in: .rect(cornerRadius: cornerRadius))
    }
}
