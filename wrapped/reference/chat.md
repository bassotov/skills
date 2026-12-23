# In a chat that cannot run code

You do the part that matters: the questions, the story, the choice of pictures. Then you write the board as one block of JSON, and they paste it at **https://barbash.in/wrapped-skill/make**, which draws the real page in their browser: their looks to switch, the page to save, a picture to post. Nothing is uploaded there. It works on a phone.

This file is all you need. Do not write the page in HTML yourself, and do not ask for a zip.

## 1 · Begin: four taps

One short message. No stages, no report on this repository, no table of sources.

1. What you already know about their year, marked "from memory": three to five lines of a few words each, to correct or strike. Nothing on it is a fact until they say so. You know nothing? Half a sentence, and on.
2. Four questions with choices. Write the choices **from what you know about them** ("Three weeks in Peru", not "Travel"). With buttons if you can show some, else lettered, and show how short an answer can be: "1 a c, 2 b, 3 a, 4 b".
   - What was your 2026 mostly about? (several)
   - Which of these did it have? A first · A record · A big change · Something small I kept doing (several)
   - Where could the numbers be? Music, books, films · Sport and health apps · Work, code or social media · My head, my photos, a notebook (several)
   - Who will see it? Anyone · Friends and family · Work · Only me
3. One line for talkers: "Or just tell me about it, messy is fine."

## 2 · A line each

At most three short questions about what they picked, each with an example of how small the answer can be ("Open-water swim, August, terrified"). Say which screenshots would help and read the numbers off them. Ask what should stay off it: money, health, other people's names, their employer.

## 3 · The plan, early, with gaps

A short table: section, number, words, picture. With gaps: "Calls to Mum: how many, about?" People correct a draft gladly. Ask what is missing and what they would cut.

- 6 to 10 tiles, 2 to 4 sections named after their life. The strongest first, all pictures different.
- The title says what the year *was* ("2026, slower on purpose"), the line under it has three facts that make a stranger curious.
- **Every word is about them.** The board below is somebody else's: take its form, never its words. "First time", "never before" and "up from" only if they said so.
- **Never make up a number, a month or a day.** A guess of theirs is fine with `"exact": false`; the page writes "~". No monthly numbers? Then take a picture that needs only one: `things`, `streak`, `before_after`, `crowd`, `list`, `stamps`.

## 4 · The board

One code block with nothing else in it, valid JSON, no comments. Then: "Copy this and paste it at https://barbash.in/wrapped-skill/make". When they come back with what that page says is wrong, or with a wish, write the whole board again.

```json
{
  "year": 2026,
  "until": "2026-12-23",
  "name": "Ida Novak",
  "title": "2026, the year I went out on my own",
  "lede": "I quit in March, learned to swim and called Mum more than ever.",
  "look": "ember",
  "sections": [
    {
      "name": "Work",
      "tiles": [
        { "kind": "blocks", "words": "projects and pitches", "unit": "projects", "kinds": [
          { "name": "Won", "months": [0, 0, 1, 2, 1, 3, 2, 1, 4, 3, 2, 1] },
          { "name": "Lost", "months": [0, 0, 2, 1, 3, 1, 0, 1, 1, 2, 1, 0] } ] },
        { "kind": "things", "number": 12, "from": 3, "icon": "person", "words": "clients, up from three" },
        { "kind": "before_after", "number": 40, "suffix": " lengths", "words": "without a stop, from two", "before": { "label": "January", "piles": [2] }, "after": { "label": "December", "piles": [10, 10, 10, 10] } }
      ]
    },
    {
      "name": "People",
      "tiles": [
        { "kind": "things", "number": 61, "icon": "heart", "words": "calls to Mum", "exact": false },
        { "kind": "stamps", "words": "cities, all by train", "places": [{ "name": "Porto" }, { "name": "Tbilisi", "favourite": true }, { "name": "Oslo" }] }
      ]
    }
  ]
}
```

**The page:** `year`, `name`, `title`, `sections` are needed. `until` is the last day counted, if the year is not over. `lang` for another language (`"ru"`, `"de"`), and then every word in it. `label` instead of the year, for a trip or a season. `credit: false` takes away the small "Made with /wrapped".

**Every tile:** `kind`, `words` (what the number counts, up to ~40 letters, lower case, no full stop: number and words are one sentence) and what its picture needs. `number` with `prefix` ("$") and `suffix` (" km"), or `text` for a name. The number can be left out when it is only the sum or the count of the data. `unit` for pictures with months: "runs" gives "12 runs in June". `logo`: a slug from simpleicons.org ("strava", "spotify"). `list` under any picture: `[{"name": "Loathe", "value": 212}]`. `link`, `note`, `wide: true`.

| `kind` | For | Needs |
|---|---|---|
| `things` | A number of people or things, each drawn once | `number`; `from` (how many before) or `highlight` (how many in colour); `icon`: person heart dot square star book cup ticket drop |
| `streak` | Days in a row | `number` |
| `before_after` | From here to there | `before`, `after`: `{"label", "piles": [10, 10]}`, up to 7 piles, up to ~24 high |
| `crowd` | Top x % of fans, runners, readers | `top` (0.5); `words` like "of Loathe fans" |
| `list` | Top three to five | `list`, and `text` for the winner |
| `stamps` | Places | `places`: `[{"name", "date", "favourite"}]` |
| `shelf` | Books | `books`: `[{"title", "author", "pages", "favourite"}]`; `wide` from 12 on |
| `barbell` | A lift | `weight` with the bar; `unit` "kg" or "lb"; `lifts`: `[{"name", "reps"}]` |
| `record` | Minutes or plays of music | `number`; `label_top` (13 letters), `label_bottom` (17) |
| `years` | Body age against passport age | `age`, `passport` |
| `stacks` | A small number each month | `months`: 12 values, `null` = not known |
| `bars` | A bigger number each month, or a few labelled ones | `months`, or `bars`: `[{"label", "value"}]` |
| `blocks` | Several kinds of a thing by month, the one in colour first | `kinds`: `[{"name", "months"}]`, up to 6 |
| `climb` | A total that grew | `totals`: `{"2026-01-31": 1200, "2026-12-20": 3900}`, two dates or more |
| `clock` | Time of day | `hours`: 24 values, from midnight |
| `versus` | Two numbers for 2 to 6 things | `items`: `[{"name", "up", "down"}]`; `up`, `down`: `{"unit", "prefix", "icon"}` |
| `days` | Every day so far with somebody or something, or the days it happened | nothing, or `dates`: `["2026-01-31"]`; `icon` |
| `calendar` | A number for every day. Only with real daily data | `days`: `{"2026-01-31": 4}` |

`record` and `clock` are tall: put them next to each other. Narrow ones come in pairs.

**The look:** `ember` (warm paper, orange), `gazette` (white, red, serif), `meadow` (sage, green), `pool` (cool, blue), `gig` (sand, violet, loud), `sorbet` (blush, pink), `library` (sand, brick, bookish), `console` (always dark, lime, mono). Or mixed: `{"from": "library", "accent": "#7b1e34"}`. They can try all of them on the page, so do not make them choose here. Russian and other Cyrillic: `{"from": "library", "type": "novel"}`.

## 5 · After

Tell them: "Save the page" gives a file that opens anywhere and can go on any website; "Save a picture" is for posting. Offer a post in their own words if they want one. Before they post it: did the people in it say yes, and is there anything an employer should not read?
