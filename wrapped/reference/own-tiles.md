# Drawing your own

When a number deserves a picture that is not here. Usually one or two per board, and usually the ones people remember.

## Find the picture first

Say the number in things: 14 flat tyres, 9 night trains, 1,100 bedtime stories. Then ask what one of them looks like when it is simple enough to repeat. Good pictures

- are **made of the number**: count the marks and you get it,
- use **ink for most of it and the accent for the one thing** to see: the best, the latest, them,
- are flat, geometric and small in detail, so they sit with the others,
- answer a pointer with **one** gesture that belongs to the thing: a record spins, a bar bends, a crowd does a wave.

## A still one: `custom`

```json
{ "kind": "custom", "number": 9, "words": "night trains", "svg": "data/trains.svg", "source": "tickets" }
```

An SVG (in the file or inline) with a `viewBox`, 274 wide for a narrow tile or 600 for a wide one, and no `width` or `height`. Colours only as `var(--ink)`, `var(--mid)`, `var(--accent)`, `var(--dot)` (empty), `var(--tile)` (the ground), so day, night and every look work. Text 15 px or more.

## A living one: `own.js`

A file beside `wrapped.json`. Each picture is a function with the kind's name, and the tile's fields are up to you:

```js
/** A plant for every month, as high as what it gave. */
pictures.garden = (t, box) => {
  const root = el("div", "columns", t.months.map((kilos, m) => `<div>…${monthLabel(m)}</div>`).join(""));
  box.classList.add("fits");
  box.append(root);
  return monthly(t, t.months, {
    locate: monthAt(root),
    draw: (at) => [...root.children].forEach((plant, m) => plant.classList.toggle("current", m === at)),
  });
};
```

`examples/theo/own.js` and `own.css` are this one in full, and `examples/anya/own.js` has a smile with five teeth missing and forty khachapuri. Start a line with `pictures.name =` so the build finds it. `own.css` comes last, so it can also change anything else on this one board.

Only a mark of your own for `things` or `days`? Then one line does it: `ICONS.tooth = "m0.2 0.1h0.6…z";`, a path in a square of 1 that begins with a lower-case `m`, and `"icon": "tooth"` in the tile.

What a picture gets: `t`, its tile from `wrapped.json`, and `box`, the empty space under the words. What it may return:

| | |
|---|---|
| nothing | Only drawn. Add your own listeners to `box` |
| `monthly(t, values, {locate, draw})` | Twelve values, `null` for none. The tile then answers with every other tile, the keyboard and the table for screen readers |
| `{own: true, locate, say, draw}` | Something other than months can be picked. `say(at)` gives `{number, words}` |

`locate(event)` says what is under the pointer, `draw(at)` shows it, `draw(null)` goes back.

Useful from `app/`: `el(tag, class, html)` · `esc(text)` for anything a person typed · `range(n, make)` · `plate(x, y, w, h, corner)` for many rectangles in one path · `ICONS` · `per(most, limit)` and `eachIs(t, n)` when one mark stands for several · `useWave(draw, ms)` · `tip.show(html, above(node))` and `tip.hide()` · `seeded(text)` for chance that stays the same · `MONTHS`, `DAYS`, `number`, `round`, `clamp`. Classes: `ink`, `accent`, `dot`, `mark` with `faded`, `pile` (grows from the floor), `label`, `columns`, `large` and `small` (a wide tile and a phone, inside `fits`).

## Before it counts as done

- Hundreds of marks are one `<path>`, not hundreds of elements.
- It is right with `?still`: no motion, everything visible. `shoot.py` and people who turn motion off see that one.
- It fits at 320 px and is not lost at 1100. Run `shoot.py check` and look, also at night.
- The number is in the words, because the picture is hidden from screen readers.
