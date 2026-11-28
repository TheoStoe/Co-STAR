import CoreImage.CIFilterBuiltins
import SwiftUI

/// The pairing code as a scannable QR code: black modules on a white card in both appearances, because scanners need the contrast.
struct PairingQRCode: View {
    let code: PairingCode

    var body: some View {
        Group {
            if let image = Self.image(for: "costar://join?code=\(code.digits)") {
                Image(uiImage: image)
                    .interpolation(.none)
                    .resizable()
                    .scaledToFit()
            } else {
                Image(systemName: "qrcode")
                    .resizable()
                    .scaledToFit()
                    .foregroundStyle(.black)
            }
        }
        .frame(width: 200, height: 200)
        .padding(20)
        .background(.white, in: .rect(cornerRadius: 28))
        .environment(\.colorScheme, .light)
        .accessibilityElement()
        .accessibilityLabel("Pairing QR code")
        .accessibilityAddTraits(.isImage)
    }

    /// Renders one pixel per module; `.interpolation(.none)` keeps the edges sharp when scaled up.
    private static func image(for text: String) -> UIImage? {
        let filter = CIFilter.qrCodeGenerator()
        filter.message = Data(text.utf8)
        filter.correctionLevel = "M"
        guard let output = filter.outputImage,
              let cgImage = CIContext().createCGImage(output, from: output.extent) else { return nil }
        return UIImage(cgImage: cgImage)
    }
}

#Preview {
    PairingQRCode(code: SampleData.pairingCode)
}
