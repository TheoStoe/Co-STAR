# Co-Star webpage

A small, responsive introduction to Co-Star. React 19, TypeScript, Vite, Tailwind CSS 4, Framer Motion, and Lucide icons, following the stack used in SIU. The app’s monochrome palette, rounded cards, and bold system typography set the visual language; the supplied paintings add warmth.

## Run locally

Requires Node.js 22.12 or newer.

```sh
cd webpage  # from the repository root
npm ci
npm run dev
```

Open the local URL printed by Vite. The webpage is standalone; it does not need the Python backend or the iOS app running.

## Production build

```sh
npm run build
npm run preview
```

`dist/` contains the static site. The relative base supports hosting at a domain root or in a subdirectory. Generated output and dependencies are ignored by Git.

## Content and assets

- `src/App.tsx`: page sections, three-step practice explanation, coaching timing panel, clinical source cards, five screenshot tabs, and accessible screenshot viewer.
- `src/styles.css`: responsive layout, colours, typography, and reduced-motion behaviour.
- `public/images/logo.svg`: the real Co-Star logo supplied with the Averios project.
- `public/images/demo-poster.webp`: locally hosted preview image for the supplied Co-Star YouTube demo.
- `public/images/team.webp`: team-supplied hackaTUM group photo, compressed locally without cropping or changing its appearance.
- `public/images/hands.webp`: the supplied hand artwork, also used in the iOS app.
- `public/images/{overview,personas,role-brief,pairing,feedback}.webp`: real screenshots captured from the existing iPhone 17 Pro simulator on iOS 26.2. They show the app's seeded demonstration case, not real patient records. Screenshots are resized and losslessly compressed for web delivery; the interface is unmodified.

The page describes partner practice, patient case briefs, optional live AirPods cues, debriefing, and structured feedback from the app. It identifies Co-Star as developed for hackaTUM 2026 and links to the supplied Devpost project and GitHub source; there is no invented App Store or signup destination.

## Verification

- TypeScript check and production build with `npm run build`.
- Browser checks at widths from 320 to 1920 pixels.
- All five screenshot tabs, arrow/Home/End keyboard navigation, modal next/previous and Escape, mobile navigation, and local image loading.

The initial webpage requires no API keys, analytics, external fonts, backend connection, or third-party requests. The YouTube player is created only after the visitor presses Play.


## Design and motion

The visual language follows the app: near-white backgrounds, white rounded cards, black primary buttons, pill-shaped feature tabs, and bold sans-serif headings. Section headings stand on their own without numbered overlines. The original hand artwork and painted persona screenshots preserve the painting character; a small serif artwork caption is the only decorative type. The layout uses responsive web grids rather than copying an iOS screen. The origin section explicitly states that we developed Co-Star for hackaTUM 2026 and links to the supplied Devpost URL.

Motion consists of a short staggered hero entrance, short one-time scroll reveals triggered as soon as a section enters the viewport (including tall photo sections), a sliding active-tab pill, a gentle screen transition with a short horizontal movement, and a brief screenshot-viewer entrance. There are no continuously moving decorations or autoplay carousels. The hero painting and phone move gently in opposite directions as the hero scrolls away. Feature cards lift slightly on hover, with matching arrow movement on links. Movement follows scrolling or interaction, with no repeating animation. Both Framer Motion and CSS respect `prefers-reduced-motion`.

## Team photo and links

The team supplied `IMG_6649.JPG` for the shared team photo. It is displayed in full, with a subtle frame and a caption matching the people from left to right. The WebP asset is stored locally with image metadata stripped; no LinkedIn image downloads or placeholder portraits are needed.

- Simon Graeber: https://www.linkedin.com/in/simongraeber/
- Theo (Theodor) Stoecker: https://www.linkedin.com/in/theodor-stoecker/
- Ron Autenrieb: https://www.linkedin.com/in/ron-autenrieb-4a4a16152/
- Anna Friedenberger: https://www.linkedin.com/in/anna-friedenberger/

Devpost: https://devpost.com/software/rats?ref_content=user-portfolio&ref_feature=in_progress

## Imprint

A small native disclosure below the footer contains Simon Graeber's name, postal address, and email, copied from `~/IdeaProjects/SIU/frontend/src/pages/ImprintPage.tsx`. It works with keyboard navigation and needs no animation or extra dialog.

The hero shows the patient role brief; the gallery covers progress, personas, the role brief, pairing, and feedback. Screenshot viewer counts follow the gallery length.

## Pitch alignment

Content was reviewed against the four-page team-supplied `Liquid Glass Slide.pdf` on 29 November 2026. The page now explains Coached Student Training in Anamnesis through Role-play, human-first AI-assisted training, prepared versus off-script AirPods cues, and the case/evaluation foundations. It continues to describe students playing both roles rather than advertise an autonomous AI patient.

The coaching panel labels 0.25 s prepared-cue and 0.6 s generated-cue values as prototype timings from the pitch, after turn end, and separately notes approximately 0.5 s of turn-detection silence. These are not presented as guaranteed end-to-end latency. The pitch's 30× cost comparison was omitted because it does not provide a cost calculation or comparison assumptions.

Clinical source links were taken from the PDF and checked against the project source documentation: MTSamples (three adapted cases), PMC-Patients (two), DEGAM S1 / AWMF 053-065 (2024), AMBOSS Anamnese (2026), and Nikendei & Jünger / Heidelberg OSCE (2006). The original demo case remains distinct from those five adapted cases. The role-play research link is Taylor et al. (2018), DOI 10.4103/1357-6283.239040; it informs the approach and does not establish clinical validation of Co-Star. Case adaptation and attribution details remain in `backend/eval/README.md`.

## Click-to-load demo video

The supplied demo is https://youtu.be/RHhIDyL3_A8. SIU's `frontend/src/pages/HomePage.tsx` provided the privacy-enhanced embed reference. This site also defers creation of the iframe until an explicit click on Play (or Enter/Space on its button). Before that interaction, only a local WebP poster is loaded: no iframe, remote thumbnail, player API, preconnect, or YouTube request is made. Consent is not persisted, so reloading returns to the disconnected poster.

On Play the player uses `youtube-nocookie.com`, requests autoplay following the visitor's action, and retains normal YouTube controls and fullscreen support. Focus moves to the player for keyboard users. A short notice links YouTube's terms and Google's privacy policy; a direct YouTube link remains available as a fallback. Privacy-enhanced mode does not mean playback makes no third-party connections after activation.
