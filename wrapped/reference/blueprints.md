# Blueprints: from data to a picture

Start with what the number *is* and look for the picture that is made of it: 270 followers are 270 people, a streak is a string, an age is a row of years. A chart is the last resort, for things that truly rise and fall.

These are patterns to start from. Change one, mix two, or draw a new one (`own-tiles.md`).

| What they have | Picture | Why it works |
|---|---|---|
| Something on most days (commits, meditation, writing) | `calendar` | The texture of a year: gaps, sprints, holidays |
| Yes or no on each day, or every day with somebody | `days` | One mark a day, `heart` or any icon |
| A small number each month (up to ~24) | `stacks` | You can count it |
| A bigger number each month | `bars` | Plain, honest. One per board |
| Several kinds of a thing, by month | `blocks` | A block each, and the seasons show |
| A total that grew | `climb` | The bend is the story |
| Top x % of listeners, players, readers | `crowd` | They stand in the front row |
| A number of people or things, now or then and now | `things` | Everyone is drawn. The new ones are in colour |
| Two numbers for each of a few projects | `versus` | Effort up, result down |
| From here to there | `before_after` | Progress in one look |
| A streak | `streak` | A string of days with a flame at the end |
| Body age against passport age | `years` | A life in dots, some of them handed back |
| Weights | `barbell` | Real plates, and it can be lifted |
| Plays, minutes or a release | `record` | It spins |
| Books | `shelf` | Spines, as tall as their pages |
| Places | `stamps` | A page of a passport |
| Time of day | `clock` | Owls and larks |
| Top five of anything | `list` | Or as `list` under any other picture |
| Anything else | `own.js`, or `custom` for a still SVG | See `own-tiles.md` |

## The page: `wrapped.json`

```json
{
  "year": 2026, "until": "2026-12-22",
  "name": "Mira Solberg",
  "title": "2026, the year I went out on my own",
  "lede": "Three facts that make a stranger curious.",
  "look": "ember",
  "sections": [{ "name": "Work", "tiles": [] }]
}
```

Must have: `year`, `name`, `title`, `sections`.
May have: `lede` · `until` (the last day counted; days after it are faint) · `label` (instead of the year on cards) · `description` (for search, default the lede) · `lang` (`en-GB`; also decides 1,234 or 1.234 or 1 234) · `url` · `years` (`[{"label": "2025", "href": "../2025/"}]`) · `links` (top right) · `footnote` · `noindex: true` · `credit: false` · `share` (`{"og": [3], "poster": [1, 4, 5], "dark": true}`: tiles by their place on the board) · `strings` (the page's own words: `month`, `in_month`, `at_hour`, `nothing`, `not`, `each`, `each_up`, `each_down`, `bead_week`, `credit`; the defaults are at the top of `scripts/build.py`).

A section's `name` can be left out. One section without a name is a board without headings.

## Every tile

`kind`, `words` and `source`, plus what its picture needs.

- `number` with `prefix` and `suffix` (`"$"`, `" km"`), or `text` for a name ("Agnès Varda"). Left out, the number is the sum or the count of what is drawn. `decimals` fixes their count.
- `words`: what it counts, up to ~44 letters. Start in lower case, no full stop: the number and the words are one sentence. "3,567 / contributions on two accounts".
- `unit`: for pictures with months, what one month says: "commits" gives "41 commits in March". `unit_one` for 1. In a language with more forms, all of them: `{"one": "смена", "few": "смены", "many": "смен"}`. `month_words` when one tile needs another sentence: `"{unit}: {month}"`.
- `exact`: `false` when it was measured by eye (`~` everywhere), `"total"` when only the sum is known exactly.
- `logo`: a slug from simpleicons.org or a list of them. Not there (WHOOP, Oura, their own app)? Leave it out, or `"logo_svg": {"box": "0 0 24 24", "d": "M…"}`.
- `list`: rows under the picture: `[{"name", "value", "text", "href"}]`. `text` is shown instead of the value.
- `link`: the whole tile leads there. `note`: a small line at the bottom. `wide`: across the page. `tall`: two rows high.

Long data goes into files: `"days": "data/github.json"`. The readers write files that fit.

## What each picture takes

| Kind | Needs | May have | Good to know |
|---|---|---|---|
| `calendar` | `days` `{"2026-01-31": 4}` | `steps` (from how much each of 4 shades starts), `until` | Always wide |
| `days` | nothing: every day until `until` | `dates` `["2026-01-31"]`, `icon` | Always wide |
| `stacks` | `months` (12, `null` = unknown) | `highlight` (month 0–11, or a list) | Over 24 a plate is 2, 5, 10… and the tile says so |
| `bars` | `months`, or `bars` `[{"label", "value"}]` | `highlight` | `bars` also for years or weekdays |
| `blocks` | `kinds` `[{"name", "months"}]`, the one in colour first | | Up to 6 kinds. Always wide |
| `climb` | `totals` `{"2026-01-31": 1200}`, or `days` or `months` of growth | | `totals` can be a few dates; a month between them then gets a `~` |
| `crowd` | `top` (a per cent) | `columns` | 0.5 draws 200 people, 1 draws 100. Under 0.1 they are dust |
| `things` | `number` | `from` (how many before), `highlight` (how many at the end in colour), `icon` | `icon`: person heart dot square star book cup ticket drop, or your own `ICONS.name` in `own.js`. One to five are drawn large |
| `versus` | `items` `[{"name", "up", "down"}]` (2–6), `up` and `down` `{"unit", "prefix", "icon"}` | | Always wide. Short names |
| `before_after` | `before` and `after` `{"label", "piles": [10, 10]}` | | Up to 7 piles, up to ~24 high |
| `streak` | `number` | | Over a year, a bead is a week |
| `years` | `age`, `passport` | | Older than the passport works too, and is honest |
| `barbell` | `weight`, bar included | `lifts` `[{"name", "reps"}]`, `unit` `"lb"` | Tall with lifts, beside two small tiles |
| `record` | `number` | `label_top` (13 letters), `label_bottom` (17), `grooves` (6–24) | As tall as wide |
| `shelf` | `books` `[{"title", "author", "pages", "favourite"}]` | | Titles show on up to 11 books, 27 when wide |
| `stamps` | `places` `[{"name", "code", "date", "favourite"}]` | | Up to ~20 |
| `clock` | `hours` (24, from midnight) | `highlight` | As tall as wide |
| `list` | `list` | | With `text` for the winner |

## Putting them together

- **Rhythm:** open with a wide one, then pairs. Two narrow tiles share a row, so a section needs an even number of them. The build widens one if not, and says so.
- **Same height side by side:** `record` and `clock` are tall, so give them each other. A `barbell` with lifts stands beside two small ones.
- **Months talk:** three or more pictures with months make the board come alive, because pointing at March asks all of them. Give them real months when you can.
- **One surprise:** a tile nobody else would have. Put it where the reader is about to stop.
- **Small numbers are charming.** Draw them large and say them plainly.
