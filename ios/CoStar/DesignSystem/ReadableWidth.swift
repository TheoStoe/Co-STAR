import SwiftUI

/// Maximum content widths so iPad screens don't stretch the iPhone layout edge to edge.
enum LayoutWidth {
    /// A single text column stays comfortable to read.
    static let readable: CGFloat = 640
    /// Two-column screens get more room but still don't fill a 13" iPad.
    static let wide: CGFloat = 1040
}

extension View {
    /// Caps the width and centers the content in wide containers; a no-op on iPhone, which is narrower than 640 pt.
    func readableWidth(_ maxWidth: CGFloat = LayoutWidth.readable) -> some View {
        frame(maxWidth: maxWidth)
            .frame(maxWidth: .infinity)
    }
}
