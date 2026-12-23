# wrapped

Every app sends you a Wrapped about itself. This one is about you.

Tell Claude about your year. It asks a few questions, collects your numbers (GitHub, Spotify, Strava, Apple Health, Goodreads, screenshots, a notebook), finds the story in them, and builds one page you'd be happy to post, in colours and typefaces you pick by eye.

![Two boards, two people](docs/boards.jpg)

The people here are invented. A real one, and the page this grew out of: [barbash.in/wrapped/2026](https://barbash.in/wrapped/2026).

## What you get

- **A page.** One HTML file, nothing to install or host in a special way. Works on phones, at night, with a keyboard and a screen reader. Point at a month and every tile talks about that month:

![Pointing at a month](docs/months.gif)

- **Images to post.** A link preview, a poster, a card for every tile (4:5), and a carousel PDF for LinkedIn.

![Cards](docs/cards.jpg)

- **Your look.** Eight to start from, shown with your own numbers. Mix paper, accent and typefaces, or bring your brand and your font.

![Looks](docs/looks.jpg)

## Blueprints, not a template

There are 19 ways to draw a number here: a crowd where you stand in the front row, a string of days with a flame at the end, a bar with real plates that you can lift, a shelf of books, a record that spins. Use them, change them, or have Claude draw one that only makes sense for you. The plants above are such a tile, in [30 lines](examples/theo/own.js).

And this is what came out for a nurse who moved to Tbilisi, has no GitHub or Spotify, and wanted dark cherry, in Russian. Her son lost five teeth this year, and she baked about forty khachapuri:

![Anya's board](docs/anya.jpg)

It doesn't have to be a year or a page either. A trip, a season, a project, a team and ten years all work, and so does taking only the images.

## Start

**Without installing anything:** choose what goes on your page at [barbash.in/wrapped-skill](https://barbash.in/wrapped-skill), copy the prompt it makes, and paste it into whatever AI you use. It reads this folder, asks for your numbers and makes the page right there.

**To keep it**, take the line for your tool. Then say "make my wrapped".

| Tool | |
|---|---|
| Claude app, claude.ai | Plugins (or Customize → Plugins) → Add → Add marketplace → `bassotov/skills`, then add **wrapped**. It needs "Code execution and file creation" in Settings → Capabilities |
| Claude Code | `/plugin install wrapped --marketplace bassotov/skills` (before 2.1.275: `/plugin marketplace add bassotov/skills`, then `/plugin install wrapped@bassotov`) |
| Codex, Cursor, Antigravity and [others](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) | `npx skills add bassotov/skills --skill wrapped -g` |
| No access to GitHub from there | Attach [wrapped.zip](https://github.com/bassotov/skills/releases/latest/download/wrapped.zip) to the chat, or upload it as a skill |

Or by hand: clone this repository and link `wrapped/` into `~/.claude/skills/` or `~/.agents/skills/`.

It starts with four questions you answer with a tap. Have at hand: your usernames and any year-end screenshots.

It needs Python 3.9+ (a Mac offers to install it the first time) and Chrome, Edge, Brave or Chromium for the images. Chat apps bring their own Python. What is different there: [reference/places.md](reference/places.md).

## Without any of that

Any chat will do. One that can't run code writes the page itself, as one HTML file in its canvas or artifact, from the smaller page in [reference/chat.md](reference/chat.md). The living pictures, the typefaces inside the file and the full set of share images need the skill itself.

## Privacy

Your numbers stay on your computer. The scripts that read exports send nothing anywhere. Building a page downloads typefaces (Google Fonts) and logos (Simple Icons), or the same files from npm where those two are blocked, and puts them into the file, so the finished page loads nothing from anybody. It is published only when you say so. As with anything you tell an AI, what you say and show it in the chat goes to the company that runs it. In a chat app the page is also built on that company's computers.

The footer says "Made with /wrapped". `"credit": false` takes it away.

## Status

| Part | Tested |
|---|---|
| Page, all pictures, looks, share images | Chrome on macOS, 320 to 1100 px, day and night, mouse, touch and keyboard, with invented people |
| GitHub reader | real public profiles |
| `count.py` (Goodreads, Strava, Spotify, European CSV) and `health.py` | files made up in those formats, not yet real exports |
| No browser, no network, and the network rules of a chat sandbox (only npm and GitHub) | simulated on macOS |
| Windows, Linux | not yet |

## Layout

`SKILL.md` is what the agent reads, `reference/` what it opens when it gets there. `app/` is the page (plain CSS and JavaScript), `scripts/` builds and photographs it, `examples/` are the three boards above. Uncut Sans is by Kasper Nordkvist, under the [Open Font License](app/fonts/UncutSans-LICENSE.txt).
