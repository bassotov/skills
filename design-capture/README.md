# design-capture

**Paste a URL. Learn how it was made.**

You find a website you love, tell your agent "make mine feel like this", and get the same page as everybody else, in slightly nicer colours. The agent saw a screenshot. It never saw how the thing is built.

This skill takes the page apart. Here is the first screen of [soka.health](https://soka.health), my own site, pulled into its layers:

![The first screen of a website as nine separate layers, each with its size and what it does](docs/exploded.jpg)

Every layer comes with its size, its CSS, and how it sits in the one below. Then your agent writes down what does the work, and builds yours with the same techniques and your own brand.

## What that looks like

Linear shows its app under the headline, and it somehow doesn't look like a pasted screenshot. This is what the skill measured:

> Three empty sheets stick out 8, 14 and 18px behind the window, each fainter than the last. The app's panel sits 8px inside the frame, with radius 12 inside radius 20, so the corners run parallel. A fade in the page colour, tilted 4°, swallows the bottom. One small panel stays on top of the fade, and that's the one you read.

And this is a page for a pottery studio, built from those notes. Other colours, other type, other product. No Linear in sight:

![A page for an invented pottery app, on desktop and phone](docs/greenware.jpg)

Greenware is invented. Its [DESIGN.md](examples/greenware/DESIGN.md) and [page](examples/greenware/index.html) are in the repo.

## What you get from a URL

- **How it's made.** Any part of the page as separate layers, with an exploded view and the numbers.
- **The real fonts.** Build tools often rename fonts in the CSS. The skill opens the font files, so you get the real name, who drew it, and whether you're allowed to use it.
- **The scroll, as people see it.** Pinned sections and scroll animations included, on one sheet:

  ![Twelve screens of a website in the order you scroll through them](docs/walk.jpg)

- **What moves.** Durations, curves, stagger, and which layers scroll slower than the page.
- **The numbers behind the feeling.** Spacing, type sizes, colours by how much they're used, on desktop and phone.
- **A [DESIGN.md](https://github.com/google-labs-code/design.md)** for your project, so any coding agent can build from it.

It takes 20 to 30 seconds a page. The scripts only visit the site, they send nothing anywhere.

## Start

**Claude Code**

```
/plugin install design-capture --marketplace bassotov/skills
```

**Codex, Cursor and others**

```bash
npx skills add bassotov/skills --skill design-capture -g
```

Then paste a URL:

- "How did they make this hero? https://…"
- "What font is this? https://…"
- "Make my landing page feel like https://…, but with my brand"
- "Save these five sites as references"

You need [uv](https://docs.astral.sh/uv/) and Chrome or Edge.

The scripts work without an agent too:

```bash
uv run scripts/capture.py linear.app
uv run scripts/layers.py linear.app --at "text=Pricing" --up 2
```

## What it won't do

- **Clone a site.** Structure, proportions and timing are fair to learn from. Logos, pictures, words and paid fonts belong to somebody. Captures go into a folder that git ignores, so they don't end up in your repo by accident.
- **Get past a login or a bot check.** It asks you for screenshots.
- **Read shaders.** For WebGL and canvas you get pictures, not the recipe.

If you only want tokens for Tailwind or Figma, [dembrandt](https://github.com/dembrandt/dembrandt) and [designlang](https://github.com/Manavarya09/design-extract) do that well.

## Status

| Part | Tested |
|---|---|
| Capture and layers | linear.app, soka.health, postback.sh, melius.com, example.com and local files, Chrome on macOS |
| Numbers | a second agent checked them against the live page on postback.sh. What it found is fixed, or listed in [gotchas](reference/gotchas.md) |
| Windows, Linux, Edge | not yet |

## Layout

`SKILL.md` is what the agent reads, `reference/` what it opens when it gets there: how to write a breakdown, how to write the DESIGN.md, and what to do when something looks off. `scripts/` has the two tools.
