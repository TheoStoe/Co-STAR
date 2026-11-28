# Co-Star HIG notes (iOS 27 / Xcode 27.1)

Read this before writing UI. Sources: the installed SDK `iPhoneSimulator27.1.sdk` (SwiftUI, SwiftUICore, Charts, Symbols, VisionKit `.swiftinterface`), Apple's DocC JSON for SwiftUI, the HIG and "Adopting Liquid Glass", plus `CoreGlyphs.bundle/name_availability.plist` for symbol names. Fetched 2026-11-28.
"iOS 26" means the API is available from iOS 26.0. With a deployment target of iOS 27.0, everything below except `toolbarVerticalCompressionBehavior` (27.1) needs no `#available`.
Anything marked **UNVERIFIED** is behaviour I could not confirm in the SDK or the docs. Check it in the Simulator.

## 1. Rules (most important first)

1. Liquid Glass is only for the control and navigation layer. **Never put it on content** (cards, chips, rows, figures). Use standard materials or grouped backgrounds for content. *(Materials)*
2. Use glass sparingly on custom controls, and only on the most important functional elements. System components get glass automatically. *(Materials; Adopting Liquid Glass)*
3. Don't give system bars custom backgrounds. Let `NavigationStack`/`toolbar` draw the glass, and use scroll edge effects for separation. *(Toolbars; Adopting)*
4. Each view gets at most one or two prominent buttons. Mark the preferred choice by **style, not size**: buttons in a set have the same size. *(Buttons)*
5. Use the standard Back and Close buttons. Never use a text label that says "Back" or "Close". *(Toolbars › Navigation)*
6. A key action such as Done is prominent and goes on the **trailing** side. There is only one primary action per toolbar. *(Toolbars › Actions)*
7. Choices that clarify an action the user just started go in an **action sheet (`confirmationDialog`), not a menu**. A menu is for choices the user deliberately reveals. *(Action sheets › iOS)*
8. Don't show popovers in compact width (iPhone). Present a sheet instead. *(Popovers › iOS)*
9. A segmented control switches between closely related subviews or values. Keep it to 5 or fewer segments, all text or all images, labelled with nouns. *(Segmented controls)*
10. Gauges show a value within a range, such as a score. Progress indicators show an ongoing task, so don't use `ProgressView` for scores. *(Gauges; Progress indicators)*
11. Use semantic or system colors and test light, dark and Increase Contrast. Never rely on color alone: red/green need a shape, sign or text as well. *(Color; Accessibility; Dark Mode)*
12. Respect Reduce Motion: stop automatic or repeating animation (pulses, blinking), and replace slides with fades. Motion must never be the only signal. *(Accessibility › Cognitive; Motion)*
13. Use text styles so Dynamic Type works. Default body is 17 pt, the minimum is 11 pt. Avoid Ultralight/Thin/Light weights. *(Typography)*
14. Hit targets are at least 44x44 pt (absolute minimum 28x28). Leave about 12 pt of padding around bezeled controls. *(Buttons; Accessibility › Mobility)*
15. Give every icon-only control an accessibility label. Charts and other infographics need VoiceOver labels and values. *(Adopting › Menus and toolbars; Charts)*
16. Section headers and button labels use title-style capitalization ("How to Act", "Practise Again"), never ALL CAPS. *(Adopting › Organization; Buttons › Content)*
17. Modal tasks need an obvious dismiss. Use a full-screen modal for camera views and immersive multistep tasks, and confirm before losing data. *(Modality; Sheets)*

## 2. Liquid Glass

**When to use glass:** navigation bars and toolbars (automatic), the floating bottom action bar, and the live-session control buttons (mute, end, mic).
**When not to use glass:** fact cards, summary, strength and next-time cards, chips, heatmap, list rows, the QR card and the cue card.
- Exception (product decision, 2026-11-28): the Feedback patient card and the four summary cards (score, summary, Strength, Next Time) use regular glass via `glassCard(prominent:)`; Next Time is tinted with the primary colour.
- Regular glass is the default. Clear glass is only for controls over visually rich media such as the camera viewfinder; the HIG suggests a 35 % dark dim layer when the content behind is bright.
- Only tint glass to emphasise the primary action. Tint the background, not the label, and never tint several controls. *(Color › Liquid Glass color)*

### Verified API (all `@available(iOS 26.0, *)`, visionOS unavailable unless noted)

```swift
// SwiftUICore
struct Glass: Equatable, Sendable {
  static var regular: Glass; static var clear: Glass; static var identity: Glass
  func tint(_ color: Color?) -> Glass
  func interactive(_ isEnabled: Bool = true) -> Glass
}
func glassEffect(_ glass: Glass = .regular, in shape: some Shape = DefaultGlassEffectShape()) -> some View // default shape = Capsule
struct GlassEffectContainer<Content: View>: View { init(spacing: CGFloat? = nil, @ContentBuilder content: () -> Content) }
func glassEffectID(_ id: (some Hashable & Sendable)?, in namespace: Namespace.ID) -> some View
func glassEffectUnion(id: (some Hashable & Sendable)?, namespace: Namespace.ID) -> some View
func glassEffectTransition(_ transition: GlassEffectTransition) -> some View // .matchedGeometry (default) | .materialize | .identity
// SwiftUI
static var glass: GlassButtonStyle            // .buttonStyle(.glass)
static func glass(_ glass: Glass) -> Self     // .buttonStyle(.glass(.clear))
static var glassProminent: GlassProminentButtonStyle // background takes the tint / AccentColor
func buttonSizing(_ sizing: ButtonSizing) -> some View  // .automatic | .flexible | .fitted (also visionOS)
func safeAreaBar(edge: VerticalEdge, alignment: HorizontalAlignment = .center, spacing: CGFloat? = nil, @ContentBuilder content: () -> some View) -> some View
func scrollEdgeEffectStyle(_ style: ScrollEdgeEffectStyle?, for edges: Edge.Set) -> some View // .automatic | .hard | .soft
func scrollEdgeEffectHidden(_ hidden: Bool = true, for edges: Edge.Set = .all) -> some View
func backgroundExtensionEffect() -> some View   // for split-view/inspector heroes; not needed in this app
struct ToolbarSpacer { init(_ sizing: SpacerSizing = .flexible, placement: ToolbarItemPlacement = .automatic) } // .fixed | .flexible
func sharedBackgroundVisibility(_ visibility: Visibility) -> some ToolbarContent // .hidden = own group, no shared glass
ButtonRole.confirm, ButtonRole.close            // plus Button(role:action:) with a system-supplied label
ToolbarItemPlacement.largeTitle / .subtitle / .largeSubtitle; ConcentricRectangle; .rect(corners: .concentric)
func tabBarMinimizeBehavior(_:)                 // only relevant if a TabView is ever added
```
- Apply `.glassEffect` after the modifiers that change appearance (padding, font, frame). It captures the content as it is at that point.
- Wrap several custom glass views in one `GlassEffectContainer`. This performs better and lets them morph. Container spacing larger than the stack spacing merges the shapes even at rest.

### Snippets
```swift
// Bottom action bar (Overview: Patient + Doctor). The bar registers with the scroll edge effect.
ScrollView { content }
  .safeAreaBar(edge: .bottom) {
    GlassEffectContainer {
      HStack(spacing: 12) {
        Button("Patient", systemImage: "person") { startPatient() }
          .buttonStyle(.glass)
        Button("Doctor", systemImage: "stethoscope") { showDoctorChoice = true }
          .buttonStyle(.glassProminent)
      }
      .controlSize(.large)                // .extraLarge exists (iOS 17) if needed
      .buttonSizing(.flexible)            // UNVERIFIED for glass styles; fall back to .frame(maxWidth: .infinity) on the label
    }
    .padding(.horizontal)
  }

// Toolbar grouping: share and info share one glass group; Close stays on the leading side.
.toolbar {
  ToolbarItem(placement: .cancellationAction) { Button(role: .close) { dismiss() } }
  ToolbarItemGroup(placement: .topBarTrailing) {
    Button("Scoring Info", systemImage: "info.circle") { showInfo = true }
    ShareLink(item: summaryText)
  }
}
// Use ToolbarSpacer(.fixed) between items that must not share a background.
// Use .sharedBackgroundVisibility(.hidden) on an item that should float alone, for example a status chip.

// Interactive tinted glass on a custom circular control, only when no button style fits:
Image(systemName: "mic.fill").font(.title).frame(width: 88, height: 88)
  .glassEffect(.regular.interactive(), in: .circle)
```

### Sheets and presentations (iOS 26+ behaviour, from the docs)
- Sheets are glass with a larger corner radius. A half sheet is inset from the screen edges and turns more opaque when it expands to full height. Don't add custom sheet or popover backgrounds.
- Action sheets (`confirmationDialog`) **originate from the button that triggered them**, not from the bottom edge. Attach the modifier to that button so the anchor is correct.
- On iPhone a popover adapts into a sheet, or a full-screen cover in landscape. You can override this with `presentationCompactAdaptation(_:)` (`.automatic`, `.none`, `.popover`, `.sheet`).
- The system draws the scroll edge effect under system bars automatically. Custom bars get it only through `safeAreaBar`; `safeAreaInset` does not provide it.

### New or changed in iOS 27 (SDK `@available(iOS 27.0)`)
- **No new Liquid Glass types or modifiers.** The glass API is unchanged from iOS 26.
- `ToolbarItemPlacement.topBarPinnedTrailing`: the item stays at the trailing edge and only moves to overflow while search is active.
- `ToolbarItemVisibilityPriority` (`.automatic`, `.low`, `.high`, `init(lowerThan:)`, `init(higherThan:)`) with `.visibilityPriority(_:)` on `ToolbarContent`. This decides which items go to overflow first.
- `toolbarOverflowMenu { … }` and `ToolbarOverflowMenu { … }`: actions that always live in the navigation bar's overflow menu. Use these instead of a home-made "…" `Menu`.
- `ToolbarPlacement.statusBar`. `toolbarVerticalCompressionBehavior(_:)` is **iOS 27.1** (`.prefersToolbarItems`, `.prefersTabBar`).
- `PickerStyle.tabs` (`TabsPickerStyle`): looks like `.segmented` on iOS, but **VoiceOver announces the options as tabs**. Use it when the segments switch subviews.
- `dismissalConfirmationDialog(_:shouldPresent:actions:)` (iOS 27): asks for confirmation when the user dismisses a view. On iOS it runs only for user-initiated dismissal.
- `NavigationTransition.crossFade`, `AnyNavigationTransition`; `swipeActions(…, onPresentationChanged:)`; `swipeActionsContainer()`; `reorderable()`/`reorderContainer`; `Section(isExpanded:content:header:)` (new initializer variant).
- `@ViewBuilder` now appears in interfaces as `@ContentBuilder` (`public typealias ContentBuilder = ViewBuilder`). Both names work.
- Many accessibility, hover and symbol APIs moved from SwiftUI to SwiftUICore (`@_originallyDefinedIn … iOS 27.0`). This is source-compatible, so keep `import SwiftUI`.
- The HIG pages for Sheets and Layout were updated 2026-03-24 ("button placement") and 2026-09-09.

## 3. Component map

Shell: the root `NavigationStack` is Overview. Each **session flow** (Your role → Pair/Join → Case → Live → Debrief → Feedback) runs inside one `.fullScreenCover` with its own `NavigationStack`, because a session is a distinct, immersive multistep task with an explicit end *(Modality)*. Add `.interactiveDismissDisabled()` during live screens and confirm before ending.

| Screen › element | Native component | Verified API | HIG adjustment to the design |
|---|---|---|---|
| Overview › large title | nav bar large title | `.navigationTitle("Overview")` (large by default in a `NavigationStack`) | System glass bar; no custom header view. |
| › profile button | toolbar item | `ToolbarItem(placement: .topBarTrailing) { Button("Profile", systemImage: "person.crop.circle") {…} }` | Bare symbol; the system draws the glass circle. |
| › "Last score 21 of 30" + delta | `Text` (+ `Gauge` optional) | `.font(.largeTitle.bold())`, `.monospacedDigit()`, `.contentTransition(.numericText(value:))` | Show the delta as "+2" plus `arrow.up` in green. Combine into one VoiceOver element: "Last score 21 of 30, up 2". |
| › "2 weeks / 6 months" | `Picker` | `.pickerStyle(.segmented)` | It filters values, so use `.segmented`, not `.tabs`. Use title case ("2 Weeks"). |
| › heatmap | Swift Charts | `Chart { RectangleMark(x: .value("Week", w), y: .value("Day", d), width: .ratio(0.9), height: .ratio(0.9)) .foregroundStyle(by: .value("Sessions", n)) .accessibilityLabel(Text(…)) }`, `chartForegroundStyleScale(domain:range:type:)`, `chartXAxis(.hidden)` | Use a monochrome opacity ramp from `.primary`. Add a text summary ("6-day streak") so meaning isn't color-only. Charts gives VoiceOver audio graphs. A `Grid` is acceptable for the 2x7 large-cell variant. |
| › category chips with delta | plain `Text` capsule (content) | `.background(.fill.tertiary, in: .capsule)` (iOS 17) | **No glass**: chips are content. Non-interactive, so no button styling. Delta as sign plus color. |
| › Sessions list + "See all" | `List`/`Section`, `NavigationLink` | `Section { ForEach(3 rows) { NavigationLink(value:) {…} } } header: { … }`; "See all" as a `NavigationLink` row or header button | Use insetGrouped rows with system disclosure chevrons, not custom cards. |
| › Patient / Doctor actions | glass buttons in a bottom bar | `safeAreaBar(edge: .bottom)` + `.glass` / `.glassProminent`, `.controlSize(.large)` | Same size for both. Doctor is the single prominent button. The prominent fill comes from the tint (see §5). |
| › "Start as doctor" choice | **`confirmationDialog`** attached to the Doctor button | `.confirmationDialog("Start as Doctor", isPresented: $show, titleVisibility: .visible) { Button("AI Patient") {…}; Button("Partner: Scan Code") {…} }` | **Use an action sheet, not a Menu** (HIG iOS: "action sheet — not a menu"). A custom bottom sheet is heavier than two choices need. Cost: iOS dialogs show **Text-only labels** (icons and subtitles are dropped), so fold "scan code" into the label. Use a `.sheet` with `.presentationDetents([.medium])` only if per-row explanations are essential. |
| Your role › back | system Back | automatic in `NavigationStack` | No custom chevron. |
| › title | nav title | `.navigationTitle("Your Role")`, `.toolbarTitleDisplayMode(.inline)` or large | — |
| › AirPods cues button | toolbar toggle | `ToolbarItem(placement: .topBarTrailing) { Toggle("AirPods Cues", systemImage: "airpods", isOn: $cues).toggleStyle(.button) }` | Bare symbol; the label is read by VoiceOver. |
| › photo + name + key facts | `Image` + `Text` + `LabeledContent` | `Image(systemName: "person.crop.square")` placeholder; `LabeledContent("Age", value: "58")` | The photo is content, so no glass. Name in `.title2.bold()`. |
| › "Background" rows | `List` + `Section("Background")` + `LabeledContent` | `List { Section("Background") { LabeledContent(…) } }.listStyle(.insetGrouped)` | Title-case header. Rows get the system height and padding. |
| › "How to act" rows | same `Section("How to Act")` | `Label("Downplays pain", systemImage: …)` or `LabeledContent` | Not ALL CAPS. |
| › bottom "Ready" | glass prominent button in a bar | `safeAreaBar(edge: .bottom) { Button("Ready") {…}.buttonStyle(.glassProminent).controlSize(.large) }` | Single primary action. |
| Pair › big title | nav large title | `.navigationTitle("Pair")` | — |
| › QR code card | `Image` from Core Image (content) | `CIFilter.qrCodeGenerator()` (`CIFilterBuiltins`, `QRCodeGenerator` in header); render with `.interpolation(.none)` | Plain white rounded card in **both** modes (QR needs contrast); no glass. `accessibilityLabel("Pairing QR code")`. |
| › "or enter code 482 913" | `Text` | `.monospacedDigit()`, `.speechSpellsOutCharacters()`, `.textSelection(.enabled)` | VoiceOver reads the digits one by one. |
| › status Waiting → Joined | `ProgressView()` + `Label` | indeterminate `ProgressView()`; `AccessibilityNotification.Announcement("Doctor joined").post()` (iOS 17); `.sensoryFeedback(.success, trigger: joined)` | An indeterminate spinner is correct while waiting. Announce the change. |
| › "Start" (disabled until joined) | prominent button | `.buttonStyle(.glassProminent).disabled(!joined)` | The system disabled style; don't fake it with opacity. |
| Live patient › name + End | nav title + toolbar button | `.navigationTitle("Thomas")`; `ToolbarItem(placement: .confirmationAction) { Button("End", role: .destructive) {…} }` | Confirm with a `confirmationDialog("End Session?")`. The destructive role gives system red. |
| › Pain / Profile | `Picker` | **`.pickerStyle(.tabs)` (iOS 27)** | It switches subviews, so VoiceOver should announce tabs. Looks identical to segmented. |
| › body figure + pulsing pain spot | custom `Canvas`/`Shape` + red `Circle` | `phaseAnimator(_:trigger:content:animation:)` gated by `@Environment(\.accessibilityReduceMotion)` | With Reduce Motion, use a static spot. `accessibilityLabel("Pain: chest, 7 of 10")`. |
| › 3 fact cards | `GroupBox` or rounded secondary background | `GroupBox { LabeledContent("Pain", value: "7/10") }` (iOS 14) | **No glass.** Native grouped background. |
| › dark "cue" card | content card, inverted | `.foregroundStyle(.background)` on `.background(.primary, in: .rect(cornerRadius: 22))` | An inverted card is fine (it flips to white in dark mode). Not glass. Keyword in `.title2.bold()`. |
| › running timer + red dot | `Text(timerInterval:)` | `Text(timerInterval: start...end, pauseTime: nil, countsDown: false, showsHours: false)` + `Image(systemName: "circle.fill").foregroundStyle(.red)` | `.monospacedDigit()`. The dot must not blink under Reduce Motion. Pair it with the text "Live". |
| Join › camera viewfinder | VisionKit in `UIViewControllerRepresentable` | `DataScannerViewController(recognizedDataTypes: [.barcode(symbologies: [.qr])])`; check `DataScannerViewController.isSupported && .isAvailable` | Full-screen camera is fine *(Modality)*. Needs `NSCameraUsageDescription`. **The scanner doesn't run in the Simulator**, so always offer the code fallback. Controls over the camera may use `.glass(.clear)`. |
| › "Enter code" | glass button → sheet with `TextField` | `.sheet { … .presentationDetents([.medium]) }`, `TextField(...).keyboardType(.numberPad)` | Sheet title "Enter Code"; Cancel leading, Join trailing. |
| › status, "Start" | as on Pair | as on Pair | — |
| Case › title "History taking" | nav title | `.navigationTitle("History Taking")` | Title case. |
| › "10 min" chip | `Label("10 min", systemImage: "timer")` (content) | `.background(.fill.tertiary, in: .capsule)` | No glass; not a button. |
| › photo + name, "Reason for visit" quote | `Text` in a `GroupBox` | `Label("Reason for Visit", systemImage: "quote.opening")` | Quote in `.title3`; italics optional. |
| › "Take your own notes" | `Label` | `Label("Take your own notes", systemImage: "pencil.line")` | Informational text, not a control. |
| › "Ready" | as on Your role | as on Your role | — |
| Live doctor › "Live" + red dot | `Label` in the principal/title area | `ToolbarItem(placement: .principal)` or `.navigationTitle` | Red is only for live state, paired with text. |
| › avatar with pulsing rings | custom `Circle` strokes | `phaseAnimator` gated by Reduce Motion | Keep it low-amplitude and slow. Static rings under Reduce Motion. |
| › large timer | `Text(timerInterval:…)` | `.font(.system(size: s, weight: .semibold, design: .rounded))` with `@ScaledMetric(relativeTo: .largeTitle) var s = 56` | Avoid light weights. It must scale with Dynamic Type. |
| › mute toggle | glass circle toggle | `Toggle(isOn: $muted) { Label("Mute", systemImage: muted ? "mic.slash.fill" : "mic.fill") }.toggleStyle(.button).labelStyle(.iconOnly).buttonStyle(.glass).buttonBorderShape(.circle).controlSize(.extraLarge)` | Glass is allowed here (control layer). `.contentTransition(.symbolEffect(.replace))` optional. |
| › red "End" | prominent tinted glass | `Button("End", role: .destructive) {…}.buttonStyle(.glassProminent).tint(.red)` + confirmation | The only tinted control on screen. |
| Debrief › title + "Done" | nav title + confirm button | `ToolbarItem(placement: .confirmationAction) { Button(role: .confirm) { … } }` | Trailing and prominent. Whether `.confirm` renders prominent automatically is **UNVERIFIED**; if not, add `.buttonStyle(.glassProminent)`. |
| › Doctor / Patient chips | `Picker(...).pickerStyle(.segmented)` if it selects whose view; plain labels if informational | — | Never glass chips. |
| › "Talk about" 3 checkable topics | `List` rows with a custom checkmark `ToggleStyle` | `Toggle(isOn:)` + custom `ToggleStyle` showing `checkmark.circle.fill` / `circle`; `.accessibilityAddTraits(.isSelected)` | `.checkbox` toggle style is **unavailable on iOS**. Header "Talk About". |
| › large mic button + rings | glass circle toggle | as mute, `.controlSize(.extraLarge)`; `symbolEffect(.pulse, isActive: listening)` | Rings static under Reduce Motion. Add `.sensoryFeedback(.start/.stop, trigger:)`. |
| › "Listening · 2:14" | `Text(timerInterval:)` | `.monospacedDigit()`, `.font(.subheadline)`, `.foregroundStyle(.secondary)` | — |
| Feedback › close | system close | `ToolbarItem(placement: .cancellationAction) { Button(role: .close) { dismiss() } }` | No custom xmark. |
| › "?" info | button → **sheet** on iPhone | `.popover(isPresented:) { … }`; let it adapt to a sheet with `.presentationDetents([.medium])` | HIG: no popovers in compact width. Use `info.circle` with the label "Scoring Info". |
| › share | `ShareLink` | `ShareLink(item: text, subject:, message:)` in the trailing group | Uses the standard `square.and.arrow.up` automatically. |
| › score ring 21 of 30 | **`Gauge` + custom `GaugeStyle`** | `Gauge(value: 21, in: 0...30) { Text("Score") } currentValueLabel: { Text("21") }.gaugeStyle(ScoreRingStyle())`; the style draws `Circle().trim(from:0,to:f).stroke(.primary, style: .init(lineWidth:, lineCap: .round))` | `.circular` gauge style is **watchOS-only**. `.accessoryCircularCapacity` is widget-sized. The custom style keeps the gauge's VoiceOver semantics. |
| › summary text card | `GroupBox` / `Section` | — | No glass. |
| › Strength / Next time | two `GroupBox`es | `GroupBox { Text(…) } label: { Label("Strength", systemImage: "hand.thumbsup") }` | — |
| › "Based on" | `LabeledContent` rows, footnote style | `LabeledContent("History", value: "AMBOSS history checklist")` | Header "Based On". |
| › 5 expandable categories | `DisclosureGroup` in a `List` section | `DisclosureGroup(isExpanded: $open[i]) { details } label: { HStack { Text(name); Spacer(); Text("4/6") } }` | The system chevron. Expanded details are plain rows. |
| › per-category bar | **`Gauge`**, not `ProgressView` | `Gauge(value: s, in: 0...max) { Text(name) }.gaugeStyle(.linearCapacity)` (iOS 16) | A score is a value in a range *(Gauges)*. `.tint(.primary)` for monochrome. |
| › "Practise again" | prominent bar button | `safeAreaBar(edge: .bottom)` + `.glassProminent` | Label "Practise Again". |

## 4. SF Symbols (all verified in `name_availability.plist`, iOS 13 or later unless noted)

| Use | Symbol |
|---|---|
| back / close | system-provided (`NavigationStack` back, `Button(role: .close)`); raw names `chevron.left`, `xmark` |
| profile | `person.crop.circle` |
| doctor | `stethoscope` (iOS 14) |
| patient | `person`, `person.fill` |
| AirPods / headphones | `airpods` (14), `airpods.pro` (18), `headphones` |
| photo placeholder | `person.crop.square`, `photo` |
| QR code | `qrcode` |
| scan | `qrcode.viewfinder`, `camera.viewfinder`, `viewfinder` |
| enter code | `keyboard`, `number` |
| AI | `sparkles` |
| timer / clock | `timer`, `clock`, `stopwatch` |
| notes | `pencil.line` (16), `square.and.pencil`, `note.text` (14) |
| mic | `mic`, `mic.fill`, `mic.slash`, `mic.slash.fill`, `waveform.badge.mic` (17) |
| check | `checkmark`, `checkmark.circle.fill`, `circle` |
| xmark | `xmark`, `xmark.circle.fill` |
| minus / delta | `minus`, `arrow.up`, `arrow.down`, `arrow.up.right` |
| share | `square.and.arrow.up` |
| info | `info.circle`, `questionmark.circle`, `questionmark` |
| cue | `ear` (`ear.fill` 14), `waveform` |
| strength | `hand.thumbsup`, `star.fill` |
| next time | `arrow.right`, `arrow.forward` (14), `lightbulb` |
| live dot / end | `circle.fill`, `record.circle` (14), `phone.down.fill` |
| partner / quote / body | `person.2`, `quote.opening` (15), `figure.stand` (14) |

- In toolbars, prefer symbols without borders: `info.circle` is acceptable, but don't wrap symbols in circles yourself because the glass group already provides a container.
- Symbol effects (Symbols framework): `.pulse` (17), `.bounce` (17), `.breathe` (18), `.drawOn` (26), `.variableColor`. Apply them with `symbolEffect(_:options:isActive:)`.

## 5. Typography, color, motion, accessibility

**Text styles** (iOS Large default sizes; the design's px are pt):

| Design size | Style |
|---|---|
| 34 bold | `.largeTitle.bold()` (in nav bars use `navigationTitle` instead) |
| 28 / 30 | `.title` |
| 22 | `.title2` |
| 20 | `.title3` |
| 17 semibold | `.headline` |
| 17 | `.body` |
| 16 | `.callout` |
| 15 | `.subheadline` |
| 13 | `.footnote` |
| 12 | `.caption` |
| 10 | not allowed (minimum 11 pt): use `.caption2` |

- Use `.bold()` for the emphasized weight. Display numbers of 40–56 pt use `.system(size:weight:design:)` with `@ScaledMetric(relativeTo: .largeTitle)`.
- All digits that change (timers, scores, codes): `.monospacedDigit()`, plus `.contentTransition(.numericText(value:))` for animated changes.

**Color, monochrome strategy**
- Text uses `.primary`, `.secondary` and `.tertiary`. Backgrounds use `Color(.systemBackground)` / `Color(.systemGroupedBackground)` or the List defaults. Fills use `.fill.secondary`, `.fill.tertiary` and `.fill.quaternary` (iOS 17).
- Set the app **AccentColor** asset to black in light mode and white in dark mode, each with an Increase Contrast variant. `.glassProminent` fills with the accent color.
  - **UNVERIFIED:** whether the prominent label automatically turns black on the white dark-mode fill. Check it in the Simulator; if it doesn't, set the label with `.foregroundStyle(Color(.systemBackground))`.
- Red appears only as system `.red`: live dot, pain, and `role: .destructive` End. Green appears only as `.green` for positive deltas, always with a "+" and `arrow.up`.
- Don't hard-code hex values for system colors, and never use color as the only signal.
- Don't use `.tint` on toolbars or the nav bar: they stay monochrome by default.

**Motion**
- `@Environment(\.accessibilityReduceMotion)`: when it is true, disable `phaseAnimator`/`repeatForever` rings, pulsing pain spots and blinking dots. Show a static state instead, or a cross-fade.
- **UNVERIFIED:** whether symbol effects honour Reduce Motion by themselves. Gate them as well.
- Check `accessibilityReduceTransparency` only for custom materials; system glass adapts automatically.
- Haptics: `sensoryFeedback(_:trigger:)` (iOS 17) with `.success` (partner joined), `.start`/`.stop` (recording), `.selection` (picker) and `.impact`. Use each one only with its documented meaning.

**VoiceOver and Dynamic Type**
- Label every icon-only control: `Button("Mute", systemImage:)` + `.labelStyle(.iconOnly)` gives the label for free.
- Use `.accessibilityElement(children: .combine)` for score and delta rows, and `.accessibilityValue` for gauges and timers.
- Charts: per-mark `.accessibilityLabel`; `accessibilityChartDescriptor(_:)` is available.
- Use `AccessibilityNotification.Announcement(_:).post()` for status changes (doctor joined, session ended).
- Test at the AX5 text size. At accessibility sizes, switch side-by-side rows (fact cards, the two bottom buttons) to vertical stacks, for example with `ViewThatFits` or a `dynamicTypeSize` check. Keep truncation minimal.
- Hit targets are at least 44x44 pt. Glass buttons with `.controlSize(.large)` or larger satisfy this.
- If you add an `.accessibilityLargeContentViewer` for toolbar items: the API exists (iOS 15+).

## 6. Gotchas (checked against the 27.1 SDK)

- `GaugeStyle.circular` and `.linear` are **unavailable on iOS** (watchOS only). On iOS use `.linearCapacity`, `.accessoryCircular`, `.accessoryCircularCapacity`, `.accessoryLinear`, `.accessoryLinearCapacity`, or a custom `GaugeStyle`.
- `ToggleStyle.checkbox` is unavailable on iOS. `ButtonToggleStyle` (`.button`) is fine (iOS 15).
- On iOS, `confirmationDialog` only renders buttons with **`Text` labels**; other views are omitted. Its Cancel button is automatic.
- `.glassProminent` is a **static var** and `.glass(_:)` is a static func. There is no `.glassProminent(...)` with arguments.
- Not in the SDK: `.glassBackgroundEffect` (visionOS only), `GlassButtonStyle(.prominent)`, `.liquidGlass`, `Material.glass`, `.toolbarBackground(.glass)`.
- `glassEffect`'s default shape is a capsule. Pass `in: .rect(cornerRadius:)` for cards — though cards shouldn't be glass anyway.
- `safeAreaInset` does not register with scroll edge effects; `safeAreaBar` does. Don't stack glass on glass, such as a glass button inside a glass card.
- Hide toolbar items with `.hidden(_:)` on the item itself. Hiding only the inner view leaves an empty glass bubble.
- `ToolbarSpacer` has two forms: `ToolbarSpacer(.fixed)` and `ToolbarSpacer()` (flexible). `SpacerSizing` has only `.fixed` and `.flexible`.
- `.topBarPinnedTrailing`, `.visibilityPriority`, `toolbarOverflowMenu`, `.tabs` picker and `dismissalConfirmationDialog` are iOS **27**. `toolbarVerticalCompressionBehavior` is iOS **27.1**.
- Deprecated, so avoid:

  | Avoid | Use instead |
  |---|---|
  | `NavigationView` | `NavigationStack` |
  | `navigationBarItems` | `.toolbar` |
  | `navigationBarLeading` / `navigationBarTrailing` | `topBarLeading` / `topBarTrailing` |
  | `navigationBarTitle` | `navigationTitle` |
  | `actionSheet` | `confirmationDialog` |
  | `foregroundColor` | `foregroundStyle` |
  | `cornerRadius()` | `clipShape(.rect(cornerRadius:))` |
  | `accentColor()` | `tint` / AccentColor asset |
  | `edgesIgnoringSafeArea` | `ignoresSafeArea` |
  | `onChange(of:perform:)` | two- or zero-parameter `onChange` |
  | `background(_:alignment:)` / `overlay(_:alignment:)` | the `alignment:content:` forms |

- `UIBarButtonItem.Style.done` is deprecated in favour of `.prominent` (iOS 26). In SwiftUI use `.confirmationAction` with `role: .confirm`.
- Section headers are no longer uppercased by the system. Write "How to Act", not "HOW TO ACT".
- `ProgressView(value:)` with `.circular` style: don't use it for a score ring. Determinate circular rendering on iOS is **UNVERIFIED**.
- The DataScanner (VisionKit) needs a real device with a camera. Guard with `isSupported`/`isAvailable` and show the "Enter code" path in the Simulator.
- `Info.plist` must contain `NSCameraUsageDescription` (Join) and `NSMicrophoneUsageDescription` (Debrief mic). Keep the screen awake during live sessions via `UIApplication.shared.isIdleTimerDisabled` (UIKit).
