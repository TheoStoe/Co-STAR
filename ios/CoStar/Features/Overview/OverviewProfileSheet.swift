import SwiftUI

/// Placeholder until a profile screen exists.
struct OverviewProfileSheet: View {
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ContentUnavailableView("Profile", systemImage: "person.crop.circle", description: Text("Your profile will appear here."))
                .navigationTitle("Profile")
                .toolbarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) { dismiss() }
                    }
                }
        }
    }
}

#Preview {
    OverviewProfileSheet()
}
