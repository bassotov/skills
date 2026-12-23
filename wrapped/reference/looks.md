# Looks

A look is a paper, one accent, and a pair of typefaces. `"look": "ember"` takes one as it is. An object mixes:

```json
"look": { "from": "gazette", "accent": "#0f7b6c" }
"look": { "paper": "cool", "accent": "#1668ff", "type": "inter", "theme": "light", "hand": null }
```

| Look | Paper | Accent | Typefaces (`*` with Cyrillic) | For |
|---|---|---|---|---|
| `ember` | warm | orange `#ff6900` | `uncut`: Uncut Sans | The one this skill comes from. Precise and friendly |
| `gazette` | white | red `#d92d20` | `editorial`: Instrument Serif, Geist | Writers, a year with a headline |
| `meadow` | sage | green `#1f8a4c` | `storybook`: Averia Serif Libre, Uncut Sans | Gardens, families, slow years |
| `pool` | cool | blue `#1668ff` | `inter`: Inter * | Clean and safe for work |
| `gig` | sand | violet `#7a3ff2` | `poster`: Bricolage Grotesque, Hanken Grotesk | Music, events, loud |
| `sorbet` | blush | pink `#f0407c` | `round`: Nunito * | Playful, soft |
| `library` | sand | brick `#b5482a` | `bookish`: Fraunces, Hanken Grotesk | Readers, quiet luxury |
| `console` | sage, always dark | lime `#8ee04e` | `mono`: JetBrains Mono * | Developers |

**Paper:** a name from the table, or their own: `{"paper": "#fffaf0", "ink": "#22201c"}`, with `dark_paper` and `dark_ink` if the night should not be worked out from them. A dark paper with a light ink is taken as the night.
**Accent:** any hex. If it is too pale for the paper, the build moves it just far enough and says so. `accent_dark` sets the night's own.
**Type:** a name from the table, `novel` (Literata and Golos Text, bookish with Cyrillic), any two families from Google Fonts (`{"title": "Young Serif", "title_weight": 400, "text": "Figtree"}`), or their files (`{"title": "fonts/Brand.woff2", "text": "Inter"}`; ask whether the licence covers the web). They go into the page itself, so nothing loads from elsewhere.
**Hand:** the typeface of the name on top. `Caveat` unless you say another, `null` for plain.
**Theme:** `auto` follows the reader's system. `light` or `dark` fixes it.

## Taking a look from somewhere

From a logo, a photo or a website: take the *background and text* as paper and ink, one colour as the accent, and the character of the letters. Do not collect five colours. If they love two, one is the accent and the other can be the ink, very dark.

## What keeps it good

- **One accent, on the thing to see.** Everything else is ink and its shades. A second bright colour halves the first.
- **No pure white on pure black.** Papers and inks here all lean warm, cool or green.
- **One family for the words, at most one more for the numbers.** Look at the digits when you choose: they are the largest thing on the page. Avoid old-style figures that dance on the line.
- **Room.** Leave the margins alone. A tile that looks empty is usually right.
- **Motion answers, it does not perform.** Things come in once, then move only when pointed at.
