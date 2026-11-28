# Co-Star webpage

A small, responsive introduction to Co-Star. React 19, TypeScript, Vite, Tailwind CSS 4, Framer Motion, and Lucide icons, following the stack used in SIU. Warm paper tones, serif headings, and blue accents take inspiration from the supplied style reference.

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

- `src/App.tsx`: page sections, feature copy, screenshot tabs, and accessible screenshot viewer.
- `src/styles.css`: responsive layout, colours, typography, and reduced-motion behaviour.
- `public/images/logo.svg`: the real Co-Star logo supplied with the Averios project.
- `public/images/hands.webp`: the supplied hand artwork, also used in the iOS app.
- `public/images/{overview,role-brief,pairing,feedback}.webp`: real screenshots captured from the existing iPhone 17 Pro simulator on iOS 26.2. They show the app's seeded demonstration case, not real patient records. Screenshots are resized and losslessly compressed for web delivery; the interface is unmodified.

The page describes partner practice, AI patient conversations, optional live AirPods cues, debriefing, and structured feedback from the app. It identifies Co-Star as a prototype and links to the GitHub project; there is no invented App Store or signup destination.

## Verification

- TypeScript check and production build with `npm run build`.
- Browser checks at widths from 320 to 1920 pixels.
- All four screenshot tabs, arrow/Home/End keyboard navigation, modal next/previous and Escape, mobile navigation, and local image loading.

No API keys, cookies, analytics, external fonts, or backend connection are required to view the webpage.
