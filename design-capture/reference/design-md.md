# Writing the DESIGN.md

`DESIGN.md` is an open format ([google-labs-code/design.md](https://github.com/google-labs-code/design.md)) that coding agents read before they build UI. Values in the front matter, reasons in the text. It goes in the root of the user's project.

It describes **their** product. The site you learned from is named once, as a source.

## From breakdown to DESIGN.md

| From the capture | Into the file |
|---|---|
| Type sizes, line heights, tracking | `typography`, rounded to a scale of 5 to 7 steps. Real pages have strays, leave them out |
| Fonts | Theirs, or a free one with the same character. Only fonts marked "free (open licence)" may be taken directly |
| Colours | Their brand. Take the *roles* from the capture: how many neutrals, where the accent is allowed, how far apart the surfaces are |
| Radii, gaps, padding | `rounded` and `spacing`, with the relation written in the text |
| Observed animations | `motion`, and in the text what each one is for |
| Techniques from the breakdown | `## Elevation & Depth` and `## Components`, as recipes with numbers |
| "Fails when" | `## Do's and Don'ts` |

## Template

Sections can be left out, but the order is fixed.

```markdown
---
version: alpha
name: <Their product>
description: <One line: how it should feel>
colors:
  primary: "#…"        # the action colour
  on-primary: "#…"
  background: "#…"
  surface: "#…"
  on-surface: "#…"
  muted: "#…"
typography:
  display: { fontFamily: …, fontSize: 72px, fontWeight: 700, lineHeight: 1, letterSpacing: -0.03em }
  title: { … }
  body: { … }
  label: { … }
rounded: { sm: 6px, md: 12px, lg: 20px }
spacing: { tuck: 4px, step: 16px, block: 48px, section: 128px }
motion:
  enter: { duration: 1400ms, timingFunction: "cubic-bezier(0.23, 1, 0.32, 1)" }
components:
  button-primary: { backgroundColor: "{colors.primary}", textColor: "{colors.on-primary}", rounded: "{rounded.md}", padding: 12px }
---

## Overview
<Who it's for, the feeling, the one idea the page is built on.>

## Colors
<What each colour is for, and where the accent may not go.>

## Typography
## Layout
## Elevation & Depth
<The layering recipes, back to front, with numbers and their condition.>

## Shapes
<The relation between radii: inner = outer − gap.>

## Motion & Micro-interaction
<What moves, why, and what it does under prefers-reduced-motion.>

## Components
## Do's and Don'ts

<!-- Learned from: <site>, <date>. Techniques only. -->
```

Then `npx -y @google/design.md lint DESIGN.md`. Fix every error, and every contrast warning on text people have to read.

## Check it

Give the file to someone who hasn't seen the site (a fresh agent works). If they'd build the generic version of this page, the recipes are too vague. If they'd build a copy of the source, the brand is too thin.
