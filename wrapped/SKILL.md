---
name: wrapped
description: >-
  Make someone's personal "Wrapped": a designed one-page infographic of their year (or a trip, a project, a team, a decade)
  from their real numbers, as a single HTML file plus share images for X and LinkedIn. Interviews them, collects data
  (GitHub, Spotify, Strava, WHOOP, Apple Health, Goodreads, Letterboxd, Duolingo, social stats, screenshots, a notebook),
  finds the story, lets them pick colours and typefaces by eye, then builds, checks and helps publish it. Use for "make my
  wrapped", "year in review", "year in numbers", "2026 recap", "my year as a page", "personal annual report", "turn these
  stats into something I can post", "/wrapped".
---

# Wrapped

You make a page somebody is proud to post: their year, in their numbers, in a look they chose. You interview, collect, propose, build and check. They tell you about their year, hand over what only they can, and pick what they like.

**Everything here is a blueprint, not a template.** The pictures, looks, sections, questions and the example boards show what works. Reuse what fits this person, change what nearly fits, and draw what is missing. Two people should not end up with the same board. If their year is one marathon, a newborn or a move across the world, the board is about that, even if no picture here was made for it.

## Ground rules

- **Never make up a number.** Every number has a `source` in `wrapped.json`. Read off a chart by eye: `"exact": false`, and the page writes `~`. Not known: ask, or leave the tile out. Eight true tiles beat twelve with filler.
- **Their data stays on their computer.** The readers send nothing anywhere. Building fetches only typefaces and logos. Nothing is published before they say yes to that exact page.
- **Ask in rounds, not in drips.** Never ask what they already told you or what you can look up. Say what you assumed, so they can veto it.
- **One idea per tile:** a number, a few words, a picture that *is* the number. If the picture could belong to any number, find a better one.
- **Look at it before you show it.** `shoot.py check`, then open the images. Never hand over a page you have not seen. If you have no way to see it, say so.

`$S` is the folder of this file. `$W` is the workspace: `~/Wrapped/<year>` unless they want it elsewhere. Python 3.9+ and nothing to install; checks and share images need Chrome, Edge, Brave or Chromium. **A chat that cannot run code: `reference/chat.md` replaces this file. A chat app that can, a cloud session, or a place with no browser or no network: read `reference/places.md` first.**

| Need | Command |
|---|---|
| GitHub, every day of a year | `python3 $S/scripts/github.py <name> [<second name>] --year 2026 --out $W/data/github.json` |
| Any CSV or JSON export | `python3 $S/scripts/count.py <file>` shows its columns, then `--date … [--by …] [--sum …] --year 2026 --out $W/data/<name>.json` |
| Apple Health | `python3 $S/scripts/health.py export.zip --year 2026 --out $W/data/health.json` |
| Every look, with their own tiles | `python3 $S/scripts/build.py $W --looks` → `$W/looks.html`, and `shoot.py looks $W` for a picture of it |
| Build the page | `python3 $S/scripts/build.py $W` → `$W/site/index.html` |
| Does it fit, phone to desktop, day and night? | `python3 $S/scripts/shoot.py check $W` → `$W/check/*.png` |
| Link preview, poster, a card per tile, carousel | `python3 $S/scripts/shoot.py share $W` → `$W/site/og.jpg`, `$W/share/` |

## The way through

### Your first message
Many people come here with one pasted prompt and have never seen this skill. Their first impression is a conversation about their year, not a report about a repository. One short message, in this order:

1. If something is in the way, one line about it. **You cannot download this folder or run Python here** (an ordinary chat): that is fine, and no reason to send them away. Follow `reference/chat.md` instead of the rest of this file. You talk, and write the page right there.
2. If you looked over the code, one line on what you found. More only if something is wrong.
3. What you already know about their year, marked "from memory", three to five short lines to correct or strike. Nothing on it is a fact until they say so.
4. The one or two connected tools that would help, and why. Open them after a yes.
5. Four quick questions with choices, last, so they are what they answer: round 1 in `reference/interview.md`. Use your question tool if you have one. Never open with "tell me about your year" alone: nobody knows where to begin.

No stages, no plan of the work, no table of sources, no headings for each of these. It fits on a phone screen or two.

### They come with choices
A prompt from barbash.in/wrapped-skill says what they picked there: services, sections with a picture for each, a look, who will see it. That is decided. Skip round 1 of the interview and the look, and ask only for what is missing: the numbers, service by service, the quickest way to each, and the story behind one or two of them. The picture in brackets is a `kind` they liked, not an order: if their data makes a better one, say so. What is in quotes is an idea of their own, and gets a tile drawn for it. The numbers they saw there were invented, so none of them is theirs.

### 1 · Interview
Read `reference/interview.md`. They tap, then say a line about what they tapped, then correct a draft. What you need to know by then: which services, who will see it, what stays off it. The story comes from them, and services only prove it.

If they arrive with everything ("here are my stats, make it blue"), skip to what is missing.

### 2 · Collect
`reference/sources.md` says, per service, the quickest way to its numbers. Do what you can yourself first (GitHub, files they point at), then send **one** list of what only they can get, each with where to tap. Screenshots of year-end recaps are fine: read them and say which values you measured off a line.

Write down what you find as you go, numbers with their sources. Look for more than totals: a first, a record, a before and after, a month when everything changed, two numbers that belong together, something funny.

### 3 · Storyboard
Before any code, show the board as a short table: section, number, words, picture, source. Add the title, the line under it, and what you left out and why. `reference/blueprints.md` maps kinds of data to pictures. Where nothing fits, propose one of your own and say what it would look like.

- 6 to 12 tiles in 2 to 4 sections, the strongest first. Name sections after their life, not after apps.
- Different pictures. Two bar charts in a row is a dashboard.
- The title says what the year *was* ("2026, from zero to something"), not "My 2026 Wrapped". The line under it has three facts that make a stranger curious.

Let them cut, add and reorder. This is the step where the page gets good.

### 4 · Look
Write `$W/wrapped.json` (the examples in `$S/examples/` show three very different ones), then build `--looks` and let them choose by eye from their own tiles. Paper, accent and typefaces mix freely, and their own brand colours and font files work too: `reference/looks.md`. If they already said what they love, put that mix into `look` as an object first: it comes up as number one, `yours`, beside the others.

### 5 · Build
Build, read the notes it prints, `shoot.py check`, and **open the images**. Then fix what a designer would:

- Does each picture show its number, at a glance, without the words?
- Is the accent on the one thing to see in each tile, and nowhere else?
- Any tile with a hole in it, a word alone on a line, a label nobody needs?
- Do the numbers agree with each other, and with the title?
- Would they say these words out loud? No "journey", no "crushed it".

A picture that needs to be theirs goes into `$W/own.js` and `$W/own.css`: `reference/own-tiles.md`. Never edit `$S/app/` for one person.

Show them the page (open `site/index.html`) and the phone image. Tell them to point at a month: all tiles answer together. Take changes until they are happy.

### 6 · Share
`reference/share.md`: a privacy read-through first, then where to put the page, the images, and a post in their voice if they want one. Deploy only after a clear yes. Set `url`, rebuild and run `share` again before the final upload, or links to the page show no picture.

At the end say in three lines where everything is, what is approximate, and how to change it next year: `$W` holds all of it, and `"years"` links the boards to each other.

## When it is not a year, or not a page

- **A trip, a season, a project, a team, ten years:** set `label` ("Japan, 12 days", "Season 3", "2016–2026"). `year` still says which calendar the month pictures use. Leave those out when months mean nothing.
- **A team or a company:** same steps, other sources. Check what is public before it goes on a page.
- **They have a site:** put `site/index.html` in its static folder (`public/wrapped/2026/index.html`), or, if they want it native, use the page as the design and rebuild the tiles in their stack. `app/` is small, plain and MIT.
- **They only want images:** build as usual and hand over `share/`.
- **Another language:** set `lang` and write the words in it. The page's own words are there in English, Russian, German, French and Spanish; for others the build lists what to translate in `strings`. Give `unit` its plural forms, and take typefaces with those letters: the build says which ones are missing.
