import SwiftUI

/// A framed head-and-shoulders crop; the original full-body painting stays intact on the backend.
struct PatientPortraitView: View {
    let portraitPath: String?
    let initials: String
    let name: String
    var width: CGFloat = 120
    var height: CGFloat = 150
    var cornerRadius: CGFloat = 18

    @Environment(\.coStarService) private var service

    private var innerRadius: CGFloat { max(4, cornerRadius - 4) }

    var body: some View {
        AsyncImage(url: service.portraitURL(path: portraitPath)) { phase in
            if let image = phase.image {
                GeometryReader { geometry in
                    // All source paintings share a centered standing composition. Enlarge the
                    // upper portion instead of shrinking the entire figure into an avatar.
                    image
                        .resizable()
                        .aspectRatio(contentMode: .fit)
                        .frame(width: geometry.size.width * 2.5,
                               height: geometry.size.width * 3.75)
                        .offset(x: -geometry.size.width * 0.75,
                                y: -geometry.size.width * 0.10)
                }
            } else {
                ZStack {
                    Color(red: 0.96, green: 0.94, blue: 0.90)
                    Text(initials)
                        .font(.title2.weight(.medium))
                        .foregroundStyle(.secondary)
                }
            }
        }
        .clipShape(.rect(cornerRadius: innerRadius))
        .overlay {
            RoundedRectangle(cornerRadius: innerRadius)
                .strokeBorder(.black.opacity(0.12), lineWidth: 0.5)
        }
        .padding(4)
        .frame(width: width, height: height)
        .background {
            RoundedRectangle(cornerRadius: cornerRadius)
                .fill(LinearGradient(
                    colors: [Color(red: 0.97, green: 0.95, blue: 0.92),
                             Color(red: 0.86, green: 0.82, blue: 0.77),
                             Color(red: 0.96, green: 0.94, blue: 0.90)],
                    startPoint: .topLeading, endPoint: .bottomTrailing
                ))
        }
        .overlay {
            RoundedRectangle(cornerRadius: cornerRadius)
                .strokeBorder(Color(red: 0.59, green: 0.54, blue: 0.48).opacity(0.35), lineWidth: 0.75)
        }
        .shadow(color: .black.opacity(0.08), radius: 4, y: 2)
        .accessibilityLabel("Painted portrait of \(name)")
        .accessibilityAddTraits(.isImage)
    }
}

extension PatientPortraitView {
    init(patientCase: PatientCase, width: CGFloat = 120, height: CGFloat = 150, cornerRadius: CGFloat = 18) {
        self.init(portraitPath: patientCase.portraitPath, initials: patientCase.initials, name: patientCase.name,
                  width: width, height: height, cornerRadius: cornerRadius)
    }
}
