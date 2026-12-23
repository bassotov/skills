# Writing a breakdown

One file per site: `design-refs/<site>/breakdown.md`. Short enough to read in three minutes, exact enough to build from.

## The shape

```markdown
# <Site>: how it is made

<URL>, captured <date>

**In one line:** <what this page does better than others>

## The feel
<4 to 6 lines. Adjectives are allowed only with their number: "dense: 7% empty width at the sides, 128px section padding".>

## <Technique, named so you'd remember it>
**You see:** <one sentence, no CSS>
**Made of:** <the layers from back to front, each with its numbers>
**Why it works:** <one or two sentences>
**Works when / fails when:** <the condition it depends on>
**On a phone:** <what changes, or "the same">

(3 to 5 of these)

## Leave behind
<What only works with their brand, budget or audience. Fonts that need a licence.>

## Not known
<What the capture couldn't show.>
```

## What makes one good

- **Name the relation, not only the value.** "Radius 20 outside, 12 inside, 8px between them" can be reused at any size. "border-radius: 20px" can't. Look for: inner radius = outer radius − gap, sizes that step by one ratio, one colour used in two places.
- **Say what hides what.** Good pages are full of cover-ups: a fade that hides a crop, grain that hides banding, a shadow in the page colour that separates two dark things.
- **Separate the trick from the decoration.** If you can delete a layer and nobody notices, leave it out.
- **Write the condition.** Most effects depend on something nearby. This is what saves the reader from a bad copy.
- **Skip the ordinary.** Every site has buttons with 8px radius. That stays in the report.

## A worked one

From linear.app, December 2026, 1440px window. Every number is from `layers.md`.

> ## The window that sinks into the page
> **You see:** the real app, large, straight on, standing under the headline and dissolving at the bottom.
>
> **Made of**, back to front:
> 1. Three empty sheets behind the window, narrower the further back: 1296, 1265 and 1226px wide against 1320. They stick out 8, 14 and 18px above its top edge. Borders fade with distance: 6%, 4%, 2% white.
> 2. The frame: 1320 × 720, radius 20, with a shadow `0 12px 64px` *in the page colour*.
> 3. A hairline that isn't a border: a 16% white gradient masked down to its own edge.
> 4. The app's main panel, 8px inside the frame on three sides, radius 12. 20 − 8 = 12, so the corners run parallel.
> 5. Grain: a 256px tile at 60%, `overlay`.
> 6. The fade: a gradient in the page colour, wider than the window (1600px) and tilted: `linear-gradient(-4.24deg, page 36.73%, transparent 70.47%)`.
> 7. One small panel on top of the fade, so it stays sharp while the rest sinks.
>
> **Why it works:** the panel inside the frame says "application", not "screenshot". The tilt stops the fade from looking like a ruler line. The sharp panel on top gives the eye one thing to read.
>
> **Works when** the page behind is one flat colour. **Fails** over a picture or a gradient, because the fade needs a single colour to fade into.
>
> **On a phone:** the whole window is drawn at two thirds (887px wide, radius 13.4) and runs off the right edge. It isn't squeezed to fit, so the text in it stays readable. The tilted fade becomes two straight ones: down to the page colour, and 160px in from the right edge.
