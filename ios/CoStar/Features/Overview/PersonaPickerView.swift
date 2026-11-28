import SwiftUI

struct PersonaPickerView: View {
    let cases: [PatientCase]
    let selectedID: PatientCase.ID
    let onSelect: (PatientCase) -> Void

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List(cases) { patientCase in
                Button {
                    onSelect(patientCase)
                    dismiss()
                } label: {
                    HStack(spacing: 16) {
                        PatientPortraitView(patientCase: patientCase, width: 64, height: 80, cornerRadius: 12)
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 5) {
                            Text(patientCase.title)
                                .font(.headline)
                                .foregroundStyle(.primary)
                            Text(patientCase.chiefComplaint)
                                .font(.subheadline)
                                .foregroundStyle(.secondary)
                        }
                        Spacer(minLength: 0)
                        if patientCase.id == selectedID {
                            Image(systemName: "checkmark.circle.fill")
                                .foregroundStyle(.tint)
                        }
                    }
                    .padding(.vertical, 6)
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(patientCase.id == selectedID ? [.isSelected] : [])
            }
            .listStyle(.plain)
            .navigationTitle("Choose Persona")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel", role: .cancel) { dismiss() }
                }
            }
        }
    }
}
