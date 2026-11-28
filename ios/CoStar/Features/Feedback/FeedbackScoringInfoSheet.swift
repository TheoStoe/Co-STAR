import SwiftUI

/// "How this is scored": a medium sheet instead of the design's popover, which iPhone does not show (hig-notes §1.8).
struct FeedbackScoringInfoSheet: View {
    let sources: [ScoringSource]

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                Section("Based On") {
                    ForEach(sources) { source in
                        LabeledContent(source.area, value: source.basis)
                    }
                }
            }
            .navigationTitle("How This Is Scored")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                }
            }
        }
        .presentationDetents([.medium])
    }
}

#Preview {
    Color.clear
        .sheet(isPresented: .constant(true)) {
            FeedbackScoringInfoSheet(sources: SampleData.thomasFeedback.sources)
        }
}
