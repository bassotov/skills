---
version: alpha
name: Greenware
description: A calm tool for a messy room. Porcelain on celadon, one cobalt button.
colors:
  primary: "#1E3FA6"
  on-primary: "#FFFFFF"
  background: "#D3DED6"
  surface: "#FBFCF9"
  surface-frame: "#E9EFEA"
  on-surface: "#1D2320"
  muted: "#53605A"
  glaze-iron: "#8A4326"
  glaze-ash: "#C9B48A"
  glaze-celadon: "#86A998"
typography:
  display: { fontFamily: Bricolage Grotesque, fontSize: 80px, fontWeight: 700, lineHeight: 0.98, letterSpacing: -0.035em }
  title: { fontFamily: Bricolage Grotesque, fontSize: 26px, fontWeight: 650, lineHeight: 1.1, letterSpacing: -0.02em }
  body: { fontFamily: Hanken Grotesk, fontSize: 19px, fontWeight: 400, lineHeight: 1.5 }
  label: { fontFamily: Hanken Grotesk, fontSize: 14px, fontWeight: 500, lineHeight: 1.3 }
rounded: { sm: 8px, md: 14px, lg: 22px, full: 999px }
spacing: { tuck: 4px, inset: 8px, step: 16px, block: 48px, section: 128px }
motion:
  enter: { duration: 1200ms, timingFunction: "cubic-bezier(0.23, 1, 0.32, 1)" }
  press: { duration: 150ms, timingFunction: "cubic-bezier(0.25, 0.46, 0.45, 0.94)" }
components:
  button-primary: { backgroundColor: "{colors.primary}", textColor: "{colors.on-primary}", typography: "{typography.label}", rounded: "{rounded.full}", padding: 14px }
  window: { backgroundColor: "{colors.surface-frame}", textColor: "{colors.on-surface}", rounded: "{rounded.lg}" }
  window-panel: { backgroundColor: "{colors.surface}", textColor: "{colors.on-surface}", rounded: "{rounded.md}" }
  caption: { backgroundColor: "{colors.background}", textColor: "{colors.muted}" }
---

## Overview

Greenware runs the kiln room of a shared pottery studio: who has what on which shelf, and how the firing is going. The people using it have clay on their hands. The page is built on one idea: **show the real app, large, and let it sink into the page.**

## Colors

- **Background (celadon):** one flat colour, edge to edge. The fade under the window depends on it.
- **Surface and surface-frame (porcelain):** the app. The frame is a step darker than the panel inside it.
- **Primary (cobalt):** the button, and the line of the firing that is happening now. Nowhere else. Never a headline.
- **Glazes:** only on pots. They are data.

## Typography

Bricolage Grotesque for what is said, Hanken Grotesk for everything else. Both are free. The headline is set tight, under its own size.

## Layout

Everything hangs on the left edge of the window. The window is at most 1240px wide and starts right under the text, so the first screen always shows it.

## Elevation & Depth

The window, back to front:

1. Three empty sheets behind it, each about 28px narrower on both sides than the one before, sticking out 8, 15 and 21px at the top. Their fill fades with distance: 70%, 45%, 25%.
2. The frame, radius 22, with a wide shadow in a darker celadon, not grey.
3. A hairline made with a masked gradient: bright at the top left, gone by the middle.
4. The panel, `inset` (8px) inside the frame.
5. Grain over the window, `multiply`, very low.
6. The fade: page colour, wider than the window, tilted −4°.
7. One small card above the fade. It carries the sentence the visitor should remember.

This only works on the flat background. Over a picture, leave out the fade and show the whole window.

## Shapes

Inner radius = outer radius − gap. 22 − 8 = 14.

## Motion & Micro-interaction

The window rises 32px once, on arrival, out of a 6px blur. The small card follows 250ms later. Nothing loops. With `prefers-reduced-motion`, everything is simply there.

## Components

- **Window on a phone:** never squeezed to fit. It keeps its size, starts at the left margin and runs off the right edge.
- **Small card:** porcelain, `md` radius, one fact in `title` and one line under it.

## Do's and Don'ts

- Do use believable numbers. Potters will check them.
- Don't tilt the window or put it in a laptop.
- Don't add a second accent. A glaze colour on a button would read as a pot.

<!-- Learned from: linear.app, December 2026. Techniques only. -->
