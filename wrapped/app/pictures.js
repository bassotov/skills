/* The pictures, one function per kind. Each gets its tile's data `t` and the box to draw in, and can return:
     months   the value of every month, so the tile answers when a month is picked anywhere on the board
     own      true when what can be picked in it is not a month
     locate   what is under the pointer
     has      whether it has anything to say about what is picked
     say      the number and words for it
     draw     shows it, or goes back to normal for null
     leave    the pointer has left
   The fields each kind takes are in reference/blueprints.md, and build.py checks them. */

/** How many one mark stands for, so there are never more than `limit` marks. */
function per(most, limit) {
  for (let ten = 1; ; ten *= 10) for (const n of [1, 2, 5]) if (most / (n * ten) <= limit) return n * ten;
}

/** Says so under the picture. Nobody should have to guess. */
function eachIs(t, n) {
  if (n > 1) t.note ??= fill(say.each, { n: number.format(n), unit: unitOf(t, n) }).trim();
}

/** A rectangle with round corners, to go into one path with hundreds of others. */
function plate(x, y, width, height, corner) {
  const r = Math.min(corner, width / 2, height / 2);
  const arc = (dx, dy) => `a${round(r)} ${round(r)} 0 0 1 ${round(dx)} ${round(dy)}`;
  const across = round(width - 2 * r);
  const down = round(height - 2 * r);
  return `M${round(x + r)} ${round(y)}h${across}${arc(r, r)}v${down}${arc(-r, r)}h${-across}${arc(-r, -r)}v${-down}${arc(r, -r)}z`;
}

/** What the pictures with months share. */
function monthly(t, values, more) {
  return {
    months: values,
    has: (m) => values[m] !== null && values[m] !== undefined,
    say: (m) => ({
      number: values[m],
      prefix: t.exact === false || t.exact === "total" ? `~${t.prefix ?? ""}` : t.prefix,
      words: monthWords(t, values[m], m),
    }),
    ...more,
  };
}

/** The month at the pointer, where all twelve share the width of the box. */
const monthAt = (box) => (event) => {
  const { left, width } = box.getBoundingClientRect();
  return clamp(Math.floor(((event.clientX - left) / width) * 12), 0, 11);
};

/** A month's name, or its letter where there is no room. The box needs the class `fits`. */
const monthLabel = (m, more = "") =>
  `<span class="label large" ${more}>${esc(MONTHS.short[m])}</span><span class="label small" ${more}>${esc(MONTHS.narrow[m])}</span>`;

/** What is in colour: what the tile says, or the highest. Two can share first place, more than three share nothing. */
function accents({ highlight }, values) {
  if (highlight !== undefined) return [highlight].flat();
  const most = Math.max(...values.map((value) => value ?? -Infinity));
  const all = values.flatMap((value, i) => (value === most ? [i] : []));
  return all.length > 3 ? all.slice(-1) : all;
}

/** Slow at both ends. */
const ease = (t) => (1 - Math.cos(Math.PI * clamp(t, 0, 1))) / 2;

/** A wave through a crowd: `draw` gets the ms since it started, every frame. Not CSS, because then every person has to
 *  be an element, and hundreds of those slow the page down. */
function useWave(draw, length) {
  let frame = 0;
  return () => {
    if (frame || still) return;
    let from = null;
    const tick = (now) => {
      from ??= now;
      draw(now - from);
      frame = now - from < length ? requestAnimationFrame(tick) : 0;
    };
    frame = requestAnimationFrame(tick);
  };
}

/* One mark for one thing. In a square of 1, after a move to its top left corner. */

const STAR = (() => {
  const at = (i) => {
    const angle = (i * Math.PI) / 5 - Math.PI / 2;
    const r = i % 2 ? 0.19 : 0.43;
    return [0.5 + r * Math.cos(angle), 0.54 + r * Math.sin(angle)];
  };
  return `${range(10, (i) => {
    const [x, y] = at(i);
    const [px, py] = i ? at(i - 1) : [0, 0];
    return `${i ? "l" : "m"}${round(x - px)} ${round(y - py)}`;
  }).join("")}z`;
})();

const ICONS = {
  person:
    "m0.09 0.95v-0.06a0.41 0.36 0 0 1 0.82 0v0.06zm0.635 -0.685a0.225 0.225 0 1 1 -0.45 0a0.225 0.225 0 1 1 0.45 0z",
  heart:
    "m0.5 0.25c0.08 -0.24 0.45 -0.22 0.45 0.1c0 0.24 -0.25 0.36 -0.45 0.55c-0.2 -0.19 -0.45 -0.31 -0.45 -0.55c0 -0.32 0.37 -0.34 0.45 -0.1z",
  dot: "m0.09 0.5a0.41 0.41 0 1 1 0.82 0a0.41 0.41 0 1 1 -0.82 0z",
  square: "m0.22 0.1h0.56a0.12 0.12 0 0 1 0.12 0.12v0.56a0.12 0.12 0 0 1 -0.12 0.12h-0.56a0.12 0.12 0 0 1 -0.12 -0.12v-0.56a0.12 0.12 0 0 1 0.12 -0.12z",
  star: STAR,
  book: "m0.27 0.08h0.53a0.04 0.04 0 0 1 0.04 0.04v0.58h-0.55a0.055 0.055 0 0 0 0 0.11h0.55v0.09h-0.55a0.15 0.15 0 0 1 -0.15 -0.15v-0.5a0.17 0.17 0 0 1 0.13 -0.17z",
  cup: "m0.1 0.24h0.6v0.09h0.05a0.16 0.16 0 0 1 0 0.32h-0.06a0.24 0.24 0 0 1 -0.21 0.17h-0.14a0.24 0.24 0 0 1 -0.24 -0.24zm0.6 0.17v0.16h0.04a0.08 0.08 0 0 0 0 -0.16z",
  ticket:
    "m0.1 0.24h0.8a0.04 0.04 0 0 1 0.04 0.04v0.12a0.1 0.1 0 0 0 0 0.2v0.12a0.04 0.04 0 0 1 -0.04 0.04h-0.8a0.04 0.04 0 0 1 -0.04 -0.04v-0.12a0.1 0.1 0 0 0 0 -0.2v-0.12a0.04 0.04 0 0 1 0.04 -0.04z",
  drop: "m0.5 0.05c0.2 0.27 0.33 0.4 0.33 0.57a0.33 0.33 0 0 1 -0.66 0c0 -0.17 0.13 -0.3 0.33 -0.57z",
};

const pictures = {
  /** A year, one square a day. Two halves: beside each other they read as one year, and on phones they stack. */
  calendar(t, box) {
    const until = t.until ? dayOf(t.until) - JAN1 : UNTIL;
    const count = (day) => t.days[day.iso] ?? 0;
    const active = DAYS.map(count)
      .filter((n) => n > 0)
      .sort((a, b) => a - b);
    const most = active[active.length - 1] ?? 1;
    // Each count its own shade, or a quarter of the days for each when some have many times more than others.
    const steps =
      t.steps ?? (most <= 4 ? [1, 2, 3, 4] : [1, ...[0.25, 0.5, 0.75].map((share) => active[Math.floor(active.length * share)] + 0.001)]);
    // Nothing to tell apart: every day it happened is as good as any other.
    const even = !t.steps && active[0] === most;
    const level = (n) => (n > 0 && even ? 4 : n > 0 ? Math.max(1, steps.findLastIndex((step) => n >= step) + 1) : 0);

    // Weeks run from Monday to Sunday.
    const before = (DAYS[0].date.getUTCDay() + 6) % 7;
    const place = (i) => ({ week: Math.floor((i + before) / 7), row: (i + before) % 7 });
    const july = place(DAYS.find(({ m }) => m === 6).i).week;
    const weeks = place(YEAR_DAYS - 1).week + 1;
    const PITCH = 12.3;
    const SIZE = PITCH - 3;
    const halves = [
      { start: 0, weeks: july },
      { start: july, weeks: weeks - july },
    ];
    const wide = ({ weeks }) => weeks * PITCH - 3;
    const inHalf = (i, half) => place(i).week >= half.start && place(i).week < half.start + half.weeks;

    const root = el("div", "halves");
    root.style.gridTemplateColumns = `${wide(halves[0])}fr 3fr ${wide(halves[1])}fr`;
    root.style.setProperty("--first", `${(wide(halves[0]) / wide(halves[1])) * 100}%`);
    halves.forEach((half, h) => {
      const node = (half.node = el("div", "half"));
      if (h) node.style.gridColumn = "-2 / -1";
      let labels = "";
      let marks = "";
      for (let m = 0; m < 12; m++) {
        const days = DAYS.filter((day) => day.m === m && inHalf(day.i, half));
        if (!days.length) continue;
        const paths = {};
        for (const day of days) {
          const { week, row } = place(day.i);
          const key = `${day.i > until ? "ahead " : ""}l${day.i > until ? 0 : level(count(day))}`;
          paths[key] = (paths[key] ?? "") + plate((week - half.start) * PITCH, row * PITCH, SIZE, SIZE, 2);
        }
        marks += `<g class="mark" data-m="${m}">${Object.entries(paths)
          .map(([key, d]) => `<path class="${key}" d="${d}"/>`)
          .join("")}</g>`;
        if (days[0].d === 1)
          labels += `<span class="label" data-m="${m}" style="left:${((place(days[0].i).week - half.start) * PITCH * 100) / wide(half)}%">${esc(MONTHS.short[m])}</span>`;
      }
      node.innerHTML = `${labels}<svg viewBox="0 0 ${round(wide(half))} ${round(7 * PITCH - 3)}">${marks}<rect class="ring" width="${SIZE}" height="${SIZE}" rx="2" visibility="hidden"/></svg>`;
      root.append(node);
    });
    box.append(root);

    const ring = (day) => {
      for (const half of halves) {
        const mark = half.node.querySelector(".ring");
        const here = day !== null && inHalf(day, half);
        mark.setAttribute("visibility", here ? "visible" : "hidden");
        if (!here) continue;
        const { week, row } = place(day);
        mark.setAttribute("x", (week - half.start) * PITCH);
        mark.setAttribute("y", row * PITCH);
        const n = t.days[DAYS[day].iso];
        tip.show(`${esc(dayMonth.format(DAYS[day].date))}: ${n ? esc(amount(t, n)) : esc(say.nothing)}`, above(mark));
      }
      if (day === null) tip.hide();
    };
    const values = range(12, (m) => round(sum(DAYS.filter((day) => day.m === m && day.i <= until).map(count))));
    return monthly(
      t,
      values.map((value, m) => (DAYS.find((day) => day.m === m).i > until ? null : value)),
      {
        locate({ clientX, clientY }) {
          const boxes = halves.map(({ node }) => node.querySelector("svg").getBoundingClientRect());
          const h = clientY > boxes[1].top - 26 && clientX >= boxes[1].left ? 1 : 0;
          const { left, top, width } = boxes[h];
          const half = halves[h];
          const size = (width * PITCH) / wide(half);
          const column = clamp(Math.floor((clientX - left) / size), 0, half.weeks - 1);
          const row = Math.floor((clientY - top) / size);
          // A label stands over the week of the 1st, and the Sunday of that week is always in the new month.
          const day = (half.start + column) * 7 + (row < 0 ? 6 : Math.min(row, 6)) - before;
          ring(row >= 0 && row < 7 && day >= 0 && day < YEAR_DAYS && day <= until ? day : null);
          return DAYS[clamp(day, 0, YEAR_DAYS - 1)].m;
        },
        leave: () => ring(null),
        draw(at) {
          if (at === null) ring(null);
          for (const mark of box.querySelectorAll(".mark")) mark.classList.toggle("faded", at !== null && +mark.dataset.m !== at);
          for (const label of box.querySelectorAll(".label")) label.classList.toggle("current", +label.dataset.m === at);
        },
      },
    );
  },

  /** A column a month, or for anything else with a handful of numbers. */
  bars(t, box) {
    const all = t.bars ?? t.months.map((value, m) => ({ m, value }));
    const shown = t.bars ? all : all.filter(({ value }) => value !== null);
    const most = Math.max(...shown.map(({ value }) => value));
    const given = t.bars ? t : { highlight: t.highlight === undefined ? undefined : [t.highlight].flat().map((at) => shown.findIndex(({ m }) => m === at)) };
    const accent = accents(given, shown.map(({ value }) => value));
    const root = el(
      "div",
      `bars${shown.length > 8 ? " many" : ""}`,
      shown
        .map(
          ({ m, value, label }, i) =>
            `<div class="${accent.includes(i) ? "shown" : ""}"><i style="height:${round((value / most) * 100)}%;animation-delay:${i * 55}ms"></i>${label || shown.length <= 8 ? `<span class="label">${esc(label ?? MONTHS.short[m])}</span>` : monthLabel(m)}</div>`,
        )
        .join(""),
    );
    box.style.cssText = "display:grid;flex:1";
    box.classList.add("fits");
    box.append(root);
    const draw = (at) =>
      [...root.children].forEach((bar, i) => {
        bar.classList.toggle("shown", at === null ? accent.includes(i) : i === at);
        bar.classList.toggle("current", i === at);
        bar.firstElementChild.style.opacity = at !== null && i !== at ? 0.25 : 1;
      });
    const under = ({ clientX }) => {
      const { left, width } = root.getBoundingClientRect();
      return clamp(Math.floor(((clientX - left) / width) * shown.length), 0, shown.length - 1);
    };
    if (t.bars)
      return {
        own: true,
        locate: under,
        say: (i) => ({ number: shown[i].value, prefix: t.exact === false ? `~${t.prefix ?? ""}` : t.prefix, words: shown[i].words ?? `${unitOf(t, shown[i].value) || t.words}, ${shown[i].label}` }),
        draw,
      };
    return monthly(t, t.months, {
      locate: (event) => shown[under(event)].m,
      draw: (at) => draw(at === null ? null : shown.findIndex(({ m }) => m === at)),
    });
  },

  /** A small number each month: a pile of that many plates. */
  stacks(t, box) {
    const most = Math.max(...t.months.map((value) => value ?? 0));
    const each = per(most, 24);
    eachIs(t, each);
    const accent = accents(t, t.months);
    const WIDE = t.wide ? 38 : 18;
    // Twenty lie as high as fourteen, only thinner.
    const PITCH = Math.min(t.wide ? 9 : 7, (t.wide ? 126 : 98) / (most / each));
    const root = el(
      "div",
      "columns",
      t.months
        .map((value, m) => {
          const plates = value ? Math.max(1, Math.round(value / each)) : 0;
          const high = Math.max(1, plates) * PITCH;
          const d = plates
            ? range(plates, (n) => plate(0, high - (n + 1) * PITCH + PITCH * 0.28, WIDE, PITCH * 0.72, 1.5)).join("")
            : plate(0.5, high - PITCH + 2.5, WIDE - 1, PITCH - 3, 1.5);
          return `<div data-m="${m}"><svg class="mark" viewBox="0 0 ${WIDE} ${high}"><path class="pile ${plates ? "ink" : "hollow"}" style="animation-delay:${m * 45}ms" d="${d}"/></svg>${monthLabel(m)}</div>`;
        })
        .join(""),
    );
    box.classList.add("fits");
    box.append(root);
    const draw = (at) =>
      [...root.children].forEach((column, m) => {
        const pile = column.querySelector(".pile");
        if (!pile.classList.contains("hollow")) pile.setAttribute("class", `pile ${(at === null ? accent.includes(m) : m === at) ? "accent" : "ink"}`);
        column.querySelector(".mark").classList.toggle("faded", at !== null && m !== at);
        column.classList.toggle("current", m === at);
      });
    draw(null);
    return monthly(t, t.months, { locate: monthAt(root), draw });
  },

  /** Everything done in a month, a block each, piled up by what it was. The first kind is the one in colour. */
  blocks(t, box) {
    const totals = range(12, (m) => sum(t.kinds.map(({ months }) => months[m])));
    const each = per(Math.max(...totals), 84);
    eachIs(t, each);
    const shades = ["var(--accent)", ...[100, 64, 42, 25, 14].map((ink) => `color-mix(in oklab, var(--ink) ${ink}%, var(--wash))`)];
    const root = el("div", "columns");
    for (let m = 0; m < 12; m++) {
      const layers = t.kinds.flatMap(({ months }, k) => Array(Math.round((months[m] ?? 0) / each)).fill(k));
      const most = Math.max(...totals) / each;
      const drawn = [
        { className: "large", columns: most > 28 ? 6 : most > 12 ? 4 : 3, width: 38.4, height: 120 },
        { className: "small", columns: most > 28 ? 4 : most > 12 ? 3 : 2, width: 21, height: 140 },
      ].map(({ className, columns, width, height }) => {
        const tallest = Math.ceil(most / columns);
        const pitch = (width + 1) / columns;
        const high = Math.min(height / tallest, pitch * 1.6);
        const top = Math.max(1, Math.ceil(layers.length / columns)) * high;
        const paths = t.kinds.map((_, k) => {
          const d = layers
            .map((layer, n) =>
              layer === k ? plate((n % columns) * pitch, top - (Math.floor(n / columns) + 1) * high + 1, pitch - 1, high - 1, 1) : "",
            )
            .join("");
          return d && `<path class="block" d="${d}" style="fill:${shades[k]}"/>`;
        });
        return `<svg class="${className}" viewBox="0 0 ${width} ${round(top)}"><g class="pile" style="animation-delay:${m * 45}ms">${paths.join("")}</g></svg>`;
      });
      root.append(
        el(
          "div",
          "",
          `<div class="mark">${drawn.join("")}</div>${monthLabel(m)}`,
        ),
      );
    }
    box.classList.add("fits");
    box.append(root);
    let pointed = false;
    const at = monthAt(root);
    return monthly(t, totals, {
      locate(event) {
        pointed = true;
        const m = at(event);
        const legend = t.kinds
          .map(({ name, months }, k) => `<li><i style="background:${shades[k]}"></i>${esc(name)} <b>${number.format(months[m] ?? 0)}</b></li>`)
          .reverse();
        tip.show(`<ul>${legend.join("")}</ul>`, above(root.children[m]), true);
        return m;
      },
      leave() {
        if (pointed) tip.hide();
        pointed = false;
      },
      draw: (at) =>
        [...root.children].forEach((column, m) => {
          column.classList.toggle("current", m === at);
          column.querySelector(".mark").classList.toggle("faded", at !== null && m !== at);
        }),
    });
  },

  /** A running total. */
  climb(t, box) {
    // Points are days of the year and what the total was by then.
    let points;
    if (t.totals) points = Object.entries(t.totals).map(([iso, total]) => [dayOf(iso) - JAN1, total]);
    else if (t.days) {
      let total = 0;
      points = [[-1, 0]];
      for (const { i, iso } of DAYS) if (i <= UNTIL) points.push([i, (total += t.days[iso] ?? 0)]);
    } else {
      let total = 0;
      let day = -1;
      points = [];
      t.months.forEach((value, m) => {
        // It starts where the first month that is known does.
        if (value !== null && !points.length) points.push([day, 0]);
        day += MONTH_DAYS[m];
        if (points.length) points.push([Math.min(day, Math.max(UNTIL, day - MONTH_DAYS[m] + 1)), (total += value ?? 0)]);
      });
      const lastKnown = t.months.findLastIndex((value) => value !== null);
      points = points.slice(0, points.length - (11 - lastKnown));
    }
    points.sort(([a], [b]) => a - b);
    const [first] = points[0];
    const [last, end] = points[points.length - 1];
    const least = t.totals ? Math.min(0, ...points.map(([, total]) => total)) : 0;
    const most = Math.max(...points.map(([, total]) => total));
    const x = (day) => ((day - first) / (last - first)) * 100;
    const y = (total) => 100 - ((total - least) / (most - least || 1)) * 100;
    const totalOn = (day) => {
      const i = points.findIndex(([at]) => at >= day);
      if (i <= 0) return points[i < 0 ? points.length - 1 : 0][1];
      const [[a, from], [b, to]] = [points[i - 1], points[i]];
      return from + ((to - from) * (day - a)) / (b - a);
    };
    // A month the line covers only a corner of tells nothing.
    const months = range(12, (m) => {
      const start = DAYS.find((day) => day.m === m).i - 1;
      const stop = start + MONTH_DAYS[m];
      const from = Math.max(start, first);
      const to = Math.min(stop, last);
      return to - from < 7 ? null : { m, from, to };
    });
    // Between two known days the line is a guess, and so is a month that starts or ends there.
    const known = (day) => points.some(([at]) => Math.abs(at - day) <= 1);
    const whole = points.every(([, total]) => Number.isInteger(total));
    const values = months.map((part, m) => {
      if (!part || (t.months && t.months[m] === null)) return null;
      const climbed = totalOn(part.to) - totalOn(part.from);
      if (t.exact === false && climbed >= 1000) return Math.round(climbed / 100) * 100;
      return whole ? Math.round(climbed) : round(climbed);
    });
    const guessed = (m) => Boolean(t.totals) && !(known(months[m].from) && known(months[m].to));
    const line = (all) => all.map(([day, total], i) => `${i ? "L" : "M"}${round(x(day))} ${round(y(total))}`).join("");
    const under = (all) => `${line(all)}L${round(x(all[all.length - 1][0]))} 100L${round(x(all[0][0]))} 100z`;
    const id = `climb-${tiles.length}`;
    // From ink where it is flat to the accent at the end.
    const lifts = points.findIndex(([, total]) => total - least > (most - least) / 100);
    const off = clamp(x(points[Math.max(0, lifts - 1)][0]), 0, 80);
    const warm = (name, a, b) =>
      `<linearGradient id="${id}-${name}" gradientUnits="userSpaceOnUse" x1="0" x2="100" y1="0" y2="0"><stop offset="${off}%" stop-color="var(--ink)" stop-opacity="${a}"/><stop offset="85%" stop-color="var(--accent)" stop-opacity="${b}"/></linearGradient>`;
    const visible = months.filter(Boolean);
    box.classList.add("climb", "fits");
    box.innerHTML = `<div class="plot"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><defs>${warm("line", 1, 1)}${warm("fill", 0.12, 0.6)}<linearGradient id="${id}-down" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0.12"/></linearGradient><mask id="${id}-mask" maskUnits="userSpaceOnUse" x="0" y="0" width="100" height="100"><rect width="100" height="100" fill="url(#${id}-down)"/></mask></defs><g class="whole"><path d="${under(points)}" fill="url(#${id}-fill)" mask="url(#${id}-mask)"/><path d="${line(points)}" fill="none" stroke="url(#${id}-line)" stroke-width="2.5" stroke-linejoin="round"/></g><g class="part"></g></svg><div class="floor"></div>${visible
      // Half a month at the edge has no room for its name.
      .filter(({ from, to }) => to - from > 14)
      .map(({ m, from, to }) => {
        const at = `data-m="${m}" style="left:${round((x(from) + x(to)) / 2)}%"`;
        return visible.length > 6 ? monthLabel(m, at) : `<span class="label" ${at}>${esc(MONTHS.short[m])}</span>`;
      })
      .join("")}<div class="end"></div></div>`;
    const plot = box.firstElementChild;
    const draw = (at) => {
      const part = at === null ? null : months[at];
      const [day, total] = part ? [part.to, totalOn(part.to)] : [last, end];
      plot.querySelector(".end").style.cssText = `left:${round(x(day))}%;top:${round(y(total))}%`;
      plot.querySelector(".whole").style.opacity = part ? 0.22 : 1;
      const climbed = part && [
        [part.from, totalOn(part.from)],
        ...points.filter(([at]) => at > part.from && at < part.to),
        [part.to, totalOn(part.to)],
      ];
      plot.querySelector(".part").innerHTML = climbed
        ? `<path d="${under(climbed)}" fill="var(--accent)" fill-opacity="0.35" mask="url(#${id}-mask)"/><path d="${line(climbed)}" fill="none" stroke="var(--accent)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>`
        : "";
      for (const label of plot.querySelectorAll(".label")) label.classList.toggle("current", +label.dataset.m === at);
    };
    draw(null);
    const base = monthly(t, values, {});
    return monthly(t, values, {
      say: (m) => (guessed(m) ? { ...base.say(m), prefix: `~${t.prefix ?? ""}` } : base.say(m)),
      locate({ clientX }) {
        const { left, width } = plot.getBoundingClientRect();
        const day = first + clamp((clientX - left) / width, 0, 1) * (last - first);
        return visible.find(({ from, to }) => day >= from && day <= to)?.m ?? null;
      },
      draw,
    });
  },

  /** Among the top so many per cent: a crowd as large as it takes for that to be one of them. */
  crowd(t, box) {
    const all = clamp(Math.round(100 / t.top), 2, 2000);
    const ideal = Math.min(all, Math.max(10, Math.round(Math.sqrt(all * (t.wide ? 6 : 2)))));
    // Full rows if there is a way near enough. If not, the last row is not full, as in any hall.
    const off = (n) => Math.abs(Math.log(n / ideal));
    const full = range(all, (i) => i + 1).filter((n) => all % n === 0 && off(n) < 0.36);
    const columns = t.columns ?? full.reduce((best, n) => (off(n) <= off(best) ? n : best), full[0] ?? ideal);
    const count = Math.ceil(all / columns);
    const behind = all - (count - 1) * columns;
    /** A few people would be giants. */
    const margin = Math.max(0, (10 - columns) / 2);
    const STEP = 0.95;
    const BODY = "v-0.3a0.36 0.36 0 0 1 0.36 -0.36h0.28a0.36 0.36 0 0 1 0.36 0.36v0.3z";
    const HEAD = "a0.31 0.31 0 1 1 0.62 0a0.31 0.31 0 1 1 -0.62 0z";
    const [WAVE, HOP, LAG] = [900, 500, 20];
    const hop = (column, row, ms) => 0.45 * ease(1 - Math.abs((2 * (ms - (column * WAVE) / columns - row * LAG)) / HOP - 1));
    // In the front row, right of the middle.
    const mine = Math.min(columns - 1, Math.round(columns * 0.6));
    /** All bodies of a row, and all heads over them. */
    const row = (r, ms) => {
      let [bodies, heads] = ["", ""];
      const here = r ? columns : behind;
      for (let c = 0; c < here; c++) {
        if (r === count - 1 && c === mine) continue;
        const x = c + Math.round((columns - here) / 2) + (r % 2 ? 0.5 : 1);
        const y = (r - count + 1) * STEP - hop(c, r, ms);
        bodies += `M${(x - 0.5).toFixed(2)} ${y.toFixed(3)}${BODY}`;
        heads += `M${(x - 0.31).toFixed(2)} ${(y - 0.95).toFixed(3)}${HEAD}`;
      }
      return [bodies, heads];
    };
    const high = (count - 1) * STEP + 1.5;
    const x = mine + (count % 2 ? 1 : 0.5);
    box.classList.add("crowd");
    box.innerHTML = `<svg viewBox="${-margin} ${round(-high)} ${columns + 0.5 + 2 * margin} ${round(high)}"><g>${range(count, (r) => row(r, -1e4))
      .flat()
      .map((d) => `<path d="${d}"/>`)
      .join("")}</g><g class="me" transform="translate(${x} 0)"><path class="arms" d="M-0.36 -0.5L-0.5 -1.4M0.36 -0.5L0.5 -1.4"/><path d="M-0.5 0${BODY}"/><path d="M-0.31 -0.95${HEAD}"/></g></svg>`;
    const [crowd, me] = box.firstElementChild.children;
    const wave = useWave(
      (ms) => {
        for (let r = 0; r < count; r++) row(r, ms).forEach((d, i) => crowd.children[r * 2 + i].setAttribute("d", d));
        me.setAttribute("transform", `translate(${x} ${round(-hop(mine, count - 1, ms))})`);
      },
      WAVE + count * LAG + HOP,
    );
    box.addEventListener("pointerenter", wave);
  },

  /** One mark for every one: followers, films, coffees. With `from`, the ones there were before are in ink. */
  things(t, box) {
    const total = t.count ?? t.number;
    const each = per(total, t.wide ? 700 : 400);
    eachIs(t, each);
    const marks = Math.max(1, Math.round(total / each));
    const old = clamp(t.from === undefined ? marks - Math.round((t.highlight ?? 0) / each) : Math.round(t.from / each), 0, marks);
    // A few are drawn large, but not as large as the tile.
    const least = t.wide ? 8 : 3;
    const high = marks < (t.wide ? 16 : 6) ? 1 : clamp(Math.round(Math.sqrt(marks / (t.wide ? 5 : 2.6))), 1, 12);
    const columns = Math.max(least, Math.ceil(marks / high));
    // Column by column, so the ones who came first are on the left.
    const count = Math.ceil(marks / columns);
    const STEP = 1.12;
    const icon = ICONS[t.icon ?? "person"];
    const [HOP, LAG] = [420, 32];
    const jump = (at) => 0.5 * ease(at < 0.4 ? at / 0.4 : (1 - at) / 0.6);
    const draw = (first, end, from = [0, 0], ms = -1e4) => {
      let d = "";
      for (let i = first; i < end; i++) {
        const [c, r] = [Math.floor(i / count), i % count];
        const wait = Math.hypot(c - from[0], r - from[1]) * LAG;
        d += `M${c} ${(r * STEP + 0.1 - jump((ms - wait) / HOP)).toFixed(3)}${icon}`;
      }
      return d;
    };
    box.classList.add("things");
    box.innerHTML = `<svg viewBox="0 0 ${columns} ${round(count * STEP)}"><path class="ink" fill-rule="evenodd" d="${draw(0, old)}"/><path class="accent" fill-rule="evenodd" d="${draw(old, marks)}"/></svg>`;
    const [before, after] = box.firstElementChild.children;
    let from = [0, 0];
    const wave = useWave(
      (ms) => {
        before.setAttribute("d", draw(0, old, from, ms));
        after.setAttribute("d", draw(old, marks, from, ms));
      },
      Math.hypot(columns, count) * LAG + HOP,
    );
    box.addEventListener("pointerenter", ({ clientX, clientY }) => {
      const { left, top, width, height } = box.getBoundingClientRect();
      from = [((clientX - left) / width) * columns, ((clientY - top) / height) * count];
      wave();
    });
  },

  /** A life in dots, ten years to a row, and how many of them the body takes off. */
  years(t, box) {
    const { age, passport } = t;
    const [PITCH, R] = [28, 11];
    const all = Math.ceil(Math.max(age, passport));
    const part = (value, i) => clamp(value - i, 0, 1);
    /** A part of a year is a part of the circle, from the top towards the years before it. */
    const slice = (share) => {
      if (share >= 0.999) return `<circle r="${R}" style="fill:COLOUR;stroke:none"/>`;
      const angle = -share * 2 * Math.PI;
      return `<path style="fill:COLOUR" d="M0 0V${-R}A${R} ${R} 0 ${share > 0.5 ? 1 : 0} 0 ${round(Math.sin(angle) * R)} ${round(-Math.cos(angle) * R)}z"/>`;
    };
    const dots = range(all, (i) => {
      const [lived, body] = [part(passport, i), part(age, i)];
      const kept = Math.min(lived, body);
      let drawn = "";
      // Older than the passport says: the extra years are filled in the accent, under the others.
      if (body > lived) drawn += slice(body).replace("COLOUR", "var(--accent)");
      if (kept < lived) {
        const dashes = `${"2.9 3.35 ".repeat(Math.round(16 * lived))}0 100`;
        drawn += `<circle r="${R - 0.75}" pathLength="100" stroke-dasharray="${dashes}" transform="scale(-1 1) rotate(-90)"/>`;
      }
      if (kept > 0) drawn += slice(kept).replace("COLOUR", "var(--ink)");
      return `<g transform="translate(${R + (i % 10) * PITCH} ${R + Math.floor(i / 10) * PITCH})"><g style="animation-delay:${i * 22}ms">${drawn}</g></g>`;
    });
    box.classList.add("years-of-life");
    box.innerHTML = `<svg viewBox="0 0 ${9 * PITCH + 2 * R} ${(Math.ceil(all / 10) - 1) * PITCH + 2 * R}">${dots.join("")}</svg>`;
    const show = () => tip.show(`${esc(number.format(age))}, ${esc(say.not)} ${esc(number.format(passport))}`, above(box));
    box.addEventListener("pointerenter", show);
    box.addEventListener("pointerdown", show);
    box.addEventListener("pointerleave", ({ pointerType }) => pointerType === "mouse" && tip.hide());
  },

  /** A mark for every day of the year: all of them so far, or only `dates`. The latest one is in colour. */
  days(t, box) {
    const dates = t.dates && new Set(t.dates);
    const until = t.until ? dayOf(t.until) - JAN1 : UNTIL;
    const passed = (day) => (dates ? dates.has(day.iso) : day.i <= until);
    const latest = DAYS.findLast(passed)?.i;
    const icon = ICONS[t.icon ?? "heart"];
    const root = el("div", "columns");
    for (let m = 0; m < 12; m++) {
      const days = DAYS.filter((day) => day.m === m);
      const drawn = [
        ["large", 4],
        ["small", 3],
      ].map(([className, across]) => {
        const paths = { ink: "", accent: "", dot: "" };
        for (const day of days) {
          const kind = !passed(day) ? "dot" : day.i === latest ? "accent" : "ink";
          paths[kind] += `M${(day.d - 1) % across} ${Math.floor((day.d - 1) / across)}${icon}`;
        }
        const marks = Object.entries(paths).map(([kind, d]) => d && `<path class="${kind}" fill-rule="evenodd" d="${d}"/>`);
        return `<svg class="${className}" viewBox="0 0 ${across} ${Math.ceil(31 / across)}" style="animation-delay:${m * 45}ms">${marks.join("")}</svg>`;
      });
      root.append(
        el(
          "div",
          "",
          `<div class="mark">${drawn.join("")}</div>${monthLabel(m)}`,
        ),
      );
    }
    box.classList.add("fits");
    box.append(root);
    const values = range(12, (m) => {
      const days = DAYS.filter((day) => day.m === m);
      return days[0].i > until ? null : days.filter(passed).length;
    });
    return monthly(t, values, {
      locate: monthAt(root),
      draw: (at) =>
        [...root.children].forEach((column, m) => {
          column.classList.toggle("current", m === at);
          column.querySelector(".mark").classList.toggle("faded", at !== null && m !== at);
        }),
    });
  },

  /** Days in a row on a string, with a flame for today. */
  streak(t, box) {
    const total = t.count ?? t.number;
    // Past a year a bead is a week.
    const each = total > 366 ? 7 : 1;
    if (each > 1) t.note ??= say.bead_week;
    const beads = Math.ceil(total / each);
    const drawn = (WIDTH, row, className) => {
      const count = Math.ceil(beads / row);
      const R = Math.min(10, (WIDTH / row) * 0.32);
      const step = Math.min(26.5, R * 2.65);
      const pitch = (WIDTH - 2 * R) / (row - 1);
      const flame = Math.max(0.95, R / 10);
      const top = Math.max(4, 14 * flame - R);
      // Every second row runs back, so the string never breaks.
      const days = range(beads, (i) => {
        const r = Math.floor(i / row);
        const along = (i % row) * pitch;
        return [r % 2 ? WIDTH - R - along : R + along, R + top + r * step];
      });
      const [x, y] = days[beads - 1];
      // The string stops at the flame, or it would show through the hole in it.
      const back = (beads - 1) % row === 0 ? 0 : count % 2 ? -0.8 * R : 0.8 * R;
      const knots = [...days.slice(0, -1), ...(back ? [[x + back, y]] : [])];
      const line = knots.length > 1 ? `M${knots.map(([x, y]) => `${round(x)} ${round(y)}`).join("L")}` : "";
      const wait = (i) => `style="animation-delay:${Math.round((i * 950) / beads)}ms"`;
      const circles = days
        .slice(0, -1)
        .map(([x, y], i) => `<circle class="bead" ${wait(i)} cx="${round(x)}" cy="${round(y)}" r="${round(R)}"/>`);
      return `<svg class="streak ${className}" viewBox="0 0 ${WIDTH} ${round((count - 1) * step + 2 * R + top)}"><path class="string" stroke-width="${round(R / 2)}" d="${line}"/>${circles.join("")}<g transform="translate(${round(x)} ${round(y)}) scale(${round(flame)})"><path class="flame" ${wait(beads)} d="M0.5 -14C1.5 -9.5 10 -5.5 10 1A10 9 0 0 1 -10 1C-10 -2.5 -8 -5.2 -5.8 -6.8C-5.4 -4.8 -4.4 -3.7 -3.1 -3.5C-3.8 -7.5 -2.2 -11.5 0.5 -14ZM0.3 -2C-0.8 0.4 -3.9 1.2 -3.9 3.7A3.9 3.6 0 0 0 3.9 3.7C3.9 1 0.9 0 0.3 -2Z"/></g></svg>`;
    };
    const narrow = beads <= 49 ? 7 : beads <= 140 ? 14 : 21;
    box.innerHTML = t.wide ? drawn(600, beads > 90 ? 31 : 21, "large") + drawn(274, narrow, "small") : drawn(274, narrow, "");
    if (t.wide) box.classList.add("fits");
    for (const svg of box.children) {
      // Not :hover, so a spark that has started always gets to the flame.
      const light = () => svg.classList.add("lit");
      svg.addEventListener("pointerenter", light);
      svg.addEventListener("pointerdown", light);
      svg.addEventListener("animationend", ({ target }) => target.matches(".flame") && svg.classList.remove("lit"));
    }
  },

  /** A record that turns while a mouse is on it, and comes to rest with its label upright. */
  record(t, box) {
    const grooves = clamp(t.grooves ?? 18, 6, 24);
    const [INNER, OUTER] = [56, 134];
    const pitch = (OUTER - INNER) / grooves;
    box.innerHTML = `<div class="record"><svg viewBox="-137 -137 274 274">${range(
      grooves,
      (i) => `<circle class="groove" r="${round(INNER + (i + 0.5) * pitch)}" style="animation-delay:${i * 35}ms"/>`,
    ).join("")}<circle class="accent" r="51"/><circle class="hole" r="4.5"/><path id="over-${tiles.length}" d="M-30 0A30 30 0 0 1 30 0" fill="none"/><path id="under-${tiles.length}" d="M-41 0A41 41 0 0 0 41 0" fill="none"/><text style="letter-spacing:-0.02em"><textPath href="#over-${tiles.length}" startOffset="50%">${esc(t.label_top)}</textPath></text><text style="letter-spacing:0.04em"><textPath href="#under-${tiles.length}" startOffset="50%">${esc(t.label_bottom)}</textPath></text></svg></div>`;
    const record = box.firstElementChild;
    const disc = record.firstElementChild;
    /** Degrees a second. */
    const SPEED = 75;
    let [angle, speed, frame, on, last] = [0, 0, 0, false, 0];
    let rest = null;
    const tick = (now) => {
      const passed = Math.min(0.05, (now - last) / 1000);
      last = now;
      if (on) {
        speed += (SPEED - speed) * Math.min(1, passed * 4);
        angle += speed * passed;
      } else {
        // Slows down evenly, and stops where the label is upright.
        const at = Math.min(1, (now - rest.from) / rest.takes);
        angle = rest.angle + rest.by * (1 - (1 - at) ** 2);
        speed = ((2 * rest.by) / rest.takes) * 1000 * (1 - at);
        if (at === 1) angle = speed = 0;
      }
      disc.style.transform = `rotate(${angle % 360}deg)`;
      frame = on || speed ? requestAnimationFrame(tick) : 0;
    };
    const go = () => {
      last = performance.now();
      frame ||= requestAnimationFrame(tick);
    };
    const settle = (from, turns = 0) => {
      const by = 360 * (turns + 1) - (angle % 360);
      rest = { angle, by, from: performance.now(), takes: Math.min(5, (2 * by) / from) * 1000 };
      on = false;
      go();
    };
    if (still) return;
    record.addEventListener("pointerenter", ({ pointerType }) => {
      if (pointerType !== "mouse") return;
      on = true;
      go();
    });
    record.addEventListener("pointerleave", () => on && settle(Math.max(SPEED / 2, speed)));
    record.addEventListener("click", () => !on && settle(540, 2));
  },

  /** A bar with real plates on it. A mouse lifts it, rep after rep, and a tap lifts it once. */
  barbell(t, box) {
    const pounds = t.unit === "lb";
    const [WIDTH, HEIGHT] = [274, 162];
    // Drawn to scale, 2.2 m as wide as the tile. Only the plates are larger than life.
    const PX = WIDTH / 2.2;
    const MIDDLE = WIDTH / 2;
    const FLOOR = HEIGHT - 1;
    /** From the middle of the bar to the collar the plates lean on. */
    const COLLAR = 0.655 * PX;
    const SLEEVE = MIDDLE - COLLAR;
    const KINDS = (pounds ? [45, 25, 10, 5, 2.5] : [20, 10, 5, 2.5, 1.25]).map((weight, i) => ({
      weight,
      size: [104, 76, 56, 42, 32][i],
      thick: [16, 12, 9, 7, 6][i],
      fill: i ? "var(--ink)" : "var(--accent)",
    }));
    let left = Math.max(0, ((t.weight ?? t.number) - (pounds ? 45 : 20)) / 2);
    let at = 0;
    const plates = KINDS.flatMap((kind) => {
      const count = Math.floor(left / kind.weight + 1e-6);
      left -= count * kind.weight;
      return range(count, () => {
        const x = at;
        at += kind.thick + 2;
        return { ...kind, x };
      });
    });
    // More than the bar has room for: thinner plates.
    const squeeze = Math.min(1, (SLEEVE - 9) / (at || 1));
    const biggest = Math.max(20, ...plates.map(({ size }) => size));
    const REST = FLOOR - biggest / 2;
    const lifts = t.lifts ?? [];
    const most = Math.max(1, ...lifts.map(({ reps }) => reps));
    const reps = Math.max(1, sum(lifts.map(({ reps }) => reps)));
    // Room to lift it into. A picture for sharing does not need that.
    const top = card === null ? 0 : FLOOR - biggest - 12;
    const steel = (x, height, width) => `<rect class="steel" x="${round(x)}" y="${-height / 2}" width="${round(width)}" height="${height}" rx="1.5"/>`;
    const end = () =>
      `<g>${steel(-4, 6, SLEEVE + 4)}${steel(-6, 12, 4)}${plates
        .map(({ x, size, thick, fill }) => `<rect class="plate" x="${round(x * squeeze)}" y="${-size / 2}" width="${round(thick * squeeze)}" height="${size}" rx="3" style="fill:${fill}"/>`)
        .join("")}${steel(at * squeeze, 11, 6)}</g>`;
    box.innerHTML = `<svg viewBox="0 ${top} ${WIDTH} ${HEIGHT - top}"><line class="floor-line" x2="${WIDTH}" y1="${FLOOR}" y2="${FLOOR}"/><path class="bar"/>${end()}${end()}</svg>${
      lifts.length
        ? `<div class="lifts">${lifts
            .map(
              ({ name, reps }) =>
                `<div><div class="lift">${esc(name)} <b>${reps}</b></div><div class="reps" style="grid-template-columns:repeat(${most},1fr)">${"<i></i>".repeat(reps)}</div></div>`,
            )
            .join("")}</div>`
        : ""
    }`;
    const bar = box.querySelector(".bar");
    const ends = [...box.querySelectorAll("svg > g")];
    const marks = [...box.querySelectorAll(".reps i")];

    // Metres and seconds.
    const [GRAVITY, TOP, LOW, REP, PULL, SPRING] = [9.81, 0.36, 0.07, 1.5, 0.45, 150];
    const DAMPING = 2 * Math.sqrt(SPRING) * 0.55;
    const BEND = 2 * Math.PI * 5.5;
    const WOBBLE = 2 * Math.PI * 9;
    /** How much of the bend there is where the plates are. The ends have all of it, the middle none. */
    const AT = (COLLAR / MIDDLE) ** 2;
    const START = { phase: "rest", held: 0, y: 0, vy: 0, bend: 0, bendV: 0, tilt: 0, tiltV: 0 };
    let s = { ...START };
    let frame = 0;

    const step = (dt) => {
      const vy = s.vy;
      if (s.phase === "lift") {
        s.held += dt;
        const turn = Math.max(0, s.held - PULL) / REP;
        const target = turn < reps - 1 ? LOW + (TOP - LOW) * (0.5 + 0.5 * Math.cos(turn * 2 * Math.PI)) : TOP;
        s.vy += (SPRING * (target - s.y) - DAMPING * s.vy) * dt;
        s.y += s.vy * dt;
        s.bendV -= 0.45 * (s.vy - vy);
      }
      if (s.phase === "fall") {
        s.vy -= GRAVITY * dt;
        s.y += s.vy * dt;
        if (s.y + s.bend * AT <= 0 && s.vy < 0) {
          const hit = -s.vy;
          s.bendV += 0.5 * hit;
          s.tiltV += 1.6 * hit;
          s.vy = 0.4 * hit;
          s.y = -s.bend * AT;
          if (s.vy < 0.12) Object.assign(s, { vy: 0, phase: "rest" });
        }
      }
      s.bendV += (BEND * BEND * ((s.phase === "lift" ? -0.022 : 0) - s.bend) - 0.18 * BEND * s.bendV) * dt;
      s.bend += s.bendV * dt;
      if (s.phase === "rest") s.y = -s.bend * AT;
      // The floor holds the plates, however much the bar bends.
      if (s.y + s.bend * AT < 0) {
        s.bend = -s.y / AT;
        s.bendV = Math.max(0, s.bendV);
      }
      s.tiltV += (-WOBBLE * WOBBLE * s.tilt - 0.44 * WOBBLE * s.tiltV) * dt;
      s.tilt += s.tiltV * dt;
    };
    const draw = () => {
      const middle = REST - s.y * PX;
      const drop = s.bend * PX;
      const collar = middle - drop * AT;
      bar.setAttribute("d", `M${MIDDLE - COLLAR} ${collar}Q${MIDDLE} ${2 * middle - collar} ${MIDDLE + COLLAR} ${collar}`);
      const slope = (Math.atan((2 * drop * COLLAR) / MIDDLE ** 2) * 180) / Math.PI;
      ends.forEach((node, i) => {
        const side = i ? 1 : -1;
        node.setAttribute("transform", `translate(${MIDDLE + side * COLLAR} ${collar}) scale(${side} 1) rotate(${-slope})`);
        node.style.setProperty("--tilt", `${s.tilt}rad`);
      });
    };
    const quiet = () => Math.abs(s.bendV) < 0.03 && Math.abs(s.tilt) < 4e-3;
    const run = (once) => {
      cancelAnimationFrame(frame);
      let last = null;
      const tick = (now) => {
        const passed = Math.min(0.05, (now - (last ?? now)) / 1000);
        last = now;
        const steps = Math.max(1, Math.ceil(passed * 240));
        for (let i = 0; i < steps; i++) step(passed / steps);
        const done = s.phase === "lift" ? Math.floor((s.held - PULL) / REP + 1) : null;
        if (done !== null) marks.forEach((mark, i) => mark.classList.toggle("done", i < done));
        if (once && s.phase === "lift" && s.held > PULL + 0.25) drop();
        draw();
        if (s.phase === "rest" && quiet() && Math.abs(s.bend) < 1e-3) {
          s = { ...START };
          marks.forEach((mark) => mark.classList.remove("done"));
          draw();
          frame = 0;
        } else {
          const hangs = s.phase === "lift" && s.held > PULL + reps * REP && Math.abs(s.vy) < 2e-3 && quiet();
          frame = hangs ? 0 : requestAnimationFrame(tick);
        }
      };
      frame = requestAnimationFrame(tick);
    };
    const lift = (once) => {
      Object.assign(s, { phase: "lift", held: 0 });
      run(once);
    };
    const drop = () => {
      if (s.phase !== "lift") return;
      s.phase = "fall";
      // The loop sleeps while the bar hangs still.
      if (!frame) run(false);
    };
    draw();
    if (still) return;
    box.addEventListener("pointerenter", ({ pointerType }) => pointerType === "mouse" && lift(false));
    box.addEventListener("pointerleave", ({ pointerType }) => pointerType === "mouse" && drop());
    box.addEventListener("click", () => s.phase !== "lift" && lift(true));
  },

  /** Two numbers for each of a few things: one piles up, the other down. */
  versus(t, box) {
    const { up, down, items } = t;
    const scale = (side, key) => {
      const each = per(Math.max(...items.map((item) => item[key] ?? 0)), 72);
      return { ...side, each, icon: ICONS[side.icon ?? (key === "up" ? "person" : "dot")] };
    };
    const sides = { up: scale(up, "up"), down: scale(down, "down") };
    const units = Object.entries(sides)
      .filter(([, { each }]) => each > 1)
      .map(([key, { each, unit, prefix = "", suffix = "" }]) => fill(say[`each_${key}`], { n: `${prefix}${number.format(each)}${suffix}`, unit: unitOf({ unit }, each) }).trim());
    if (units.length) t.note ??= units.join(", ");
    const STEP = 1.08;
    const across = items.length > 4 ? 7 : 9;
    const pile = (value, side, key) => {
      // Even six people are somebody.
      const marks = value > 0 ? Math.max(1, Math.round(value / side.each)) : 0;
      const rows = Math.ceil(marks / across);
      const high = round(rows * STEP);
      if (!rows) return "";
      const drawn = range(rows, (row) => {
        const here = Math.min(across, marks - row * across);
        const y = key === "up" ? high - (row + 1) * STEP : row * STEP;
        const d = range(here, (i) => `M${(across - here) / 2 + i} 0${side.icon}`).join("");
        return `<g transform="translate(0 ${round(y)})"><g class="row" style="--i:${row}"><path fill-rule="evenodd" class="${key === "up" ? "ink" : "accent"}" d="${d}"/></g></g>`;
      });
      return `<svg style="--across:${across};--rows:${high}" viewBox="0 0 ${across} ${high}">${drawn.join("")}</svg>`;
    };
    const text = (value = 0, { prefix = "", suffix = "" }) => {
      const long = `<span class="large">${esc(prefix + number.format(value) + suffix)}</span>`;
      return `${long}<span class="small">${esc(prefix + (value < 1000 ? number : compact).format(value) + suffix)}</span>`;
    };
    const root = el(
      "div",
      "versus",
      items
        .map(
          (item) =>
            `<div><div class="up">${text(item.up, up)}${pile(item.up, sides.up, "up")}</div><div class="who" title="${esc(item.name)}">${esc(item.name)}</div><div class="down">${pile(item.down, sides.down, "down")}${text(item.down, down)}</div></div>`,
        )
        .join(""),
    );
    box.classList.add("fits");
    box.append(root);
    for (const item of root.children) {
      // Not :hover, so whoever has jumped always lands.
      const jump = () => item.classList.add("jumping");
      item.addEventListener("pointerenter", jump);
      item.addEventListener("pointerdown", jump);
      item.addEventListener("animationend", () => item.getAnimations({ subtree: true }).length || item.classList.remove("jumping"));
    }
  },

  /** Where it started and where it got to, in piles. */
  before_after(t, box) {
    const all = [...t.before.piles, ...t.after.piles];
    const each = per(Math.max(...all), 24);
    eachIs(t, each);
    const [WIDTH, HEIGHT, GAP] = [t.wide ? 600 : 274, 90, 8];
    const thick = Math.min(t.wide ? 70 : 40, (WIDTH - 28 - GAP * all.length) / all.length);
    const plates = (value) => (value > 0 ? Math.max(1, Math.round(value / each)) : 0);
    const pitch = Math.min(9, HEIGHT / Math.max(...all.map(plates)));
    const high = pitch * Math.max(...all.map(plates));
    const start = WIDTH - t.after.piles.length * thick - (t.after.piles.length - 1) * GAP;
    const pile = (value, x, i, className) =>
      `<g style="animation-delay:${i * 90}ms"><path class="${className}" style="transition-delay:${i * 45}ms" d="${range(plates(value), (n) => plate(x, high - (n + 1) * pitch + pitch * 0.1, thick, pitch * 0.8, 2)).join("")}"/></g>`;
    box.innerHTML = `<div class="sets"><svg viewBox="0 0 ${WIDTH} ${round(high)}">${t.before.piles
      .map((value, i) => pile(value, i * (thick + GAP), i, "ink"))
      .join("")}${t.after.piles
      .map((value, i) => pile(value, start + i * (thick + GAP), t.before.piles.length + i, "accent"))
      .join("")}</svg></div><div class="when"><span>${esc(t.before.label)}</span><span style="${
      t.after.piles.length > 1 ? `left:${round((start / WIDTH) * 100)}%` : "right:0"
    }">${esc(t.after.label)}</span></div>`;
  },

  /** Books on a shelf, as thick as the shelf has room for and as tall as their pages. */
  shelf(t, box, tile) {
    const pages = t.books.map(({ pages }) => pages).filter(Boolean);
    const most = Math.max(...pages, 1);
    const random = seeded(t.books.map(({ title }) => title).join());
    const spines = [100, 58, 78, 45].map((ink) => `color-mix(in oklab, var(--ink) ${ink}%, var(--wash))`);
    const root = el(
      "div",
      `shelf${t.books.length > (t.wide ? 27 : 11) ? " thin" : ""}`,
      t.books
        .map(({ title, pages, favourite }, i) => {
          const high = pages ? 52 + 46 * Math.sqrt(pages / most) : 66 + random() * 30;
          return `<span class="${favourite ? "favourite" : ""}" style="height:${round(high)}%;--spine:${spines[i % 4]};animation-delay:${Math.round((i * 700) / t.books.length)}ms"><b>${esc(title)}</b></span>`;
        })
        .join(""),
    );
    box.append(root);
    let on = null;
    const show = (i) => {
      if (i === on && (i === null || tip.on)) return;
      root.children[on]?.classList.remove("on");
      on = i;
      if (i === null) return tip.hide();
      const { title, author } = t.books[i];
      tip.show(esc(title) + (author ? `<small>${esc(author)}</small>` : ""), above(root.children[i]));
      root.children[i].classList.add("on");
    };
    const under = ({ clientX }) => {
      const i = [...root.children].findIndex((book) => clientX < book.getBoundingClientRect().right + 1);
      show(i < 0 ? null : i);
    };
    root.addEventListener("pointermove", under);
    root.addEventListener("pointerdown", under);
    root.addEventListener("pointerleave", ({ pointerType }) => pointerType === "mouse" && show(null));
    tile.leave = () => show(null);
  },

  /** A stamp for every place. */
  stamps(t, box) {
    const random = seeded(t.places.map(({ name }) => name).join());
    const best = t.places.findIndex(({ favourite }) => favourite);
    const accent = best < 0 ? t.places.length - 1 : best;
    const root = el(
      "div",
      "stamps",
      t.places
        .map(({ name, code, date }, i) => {
          const turn = round((random() - 0.5) * 14);
          const text = code ?? (name.length <= 9 ? name : name.slice(0, 3).toUpperCase());
          return `<span class="${random() > 0.55 ? "round " : ""}${i === accent ? "best" : ""}" style="--turn:${turn}deg;animation-delay:${i * 60}ms">${esc(text)}${date ? `<small>${esc(date)}</small>` : ""}</span>`;
        })
        .join(""),
    );
    // Even rows: nine are five and four, not six and three.
    const across = t.wide ? 6 : 3;
    if (t.places.length > across) root.style.cssText = `max-width:${Math.ceil(t.places.length / Math.ceil(t.places.length / across)) * 100}px;margin:auto`;
    box.append(root);
    [...root.children].forEach((stamp, i) => {
      const show = () => tip.show(esc(t.places[i].name), above(stamp));
      stamp.addEventListener("pointerenter", show);
      stamp.addEventListener("pointerdown", show);
      stamp.addEventListener("pointerleave", ({ pointerType }) => pointerType === "mouse" && tip.hide());
    });
  },

  /** What time of day: a ray for every hour, midnight on top. */
  clock(t, box) {
    const most = Math.max(...t.hours);
    const accent = accents(t, t.hours);
    const [IN, OUT] = [46, 112];
    const at = (hour, r) => {
      const angle = (hour / 24) * 2 * Math.PI;
      return [round(Math.sin(angle) * r), round(-Math.cos(angle) * r)];
    };
    const rays = t.hours.map((value, hour) => {
      const [x1, y1] = at(hour, IN);
      const [x2, y2] = at(hour, IN + 0.1 + ((OUT - IN) * value) / most);
      return `<line class="mark" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
    });
    const labels = [0, 6, 12, 18].map((hour) => {
      const [x, y] = at(hour, IN - 17);
      return `<text x="${x}" y="${y + 5}">${hour}</text>`;
    });
    box.innerHTML = `<svg class="hours" viewBox="-116 -116 232 232">${rays.join("")}${labels.join("")}</svg>`;
    const svg = box.firstElementChild;
    const lines = [...svg.querySelectorAll("line")];
    const draw = (hour) =>
      lines.forEach((ray, i) => {
        ray.classList.toggle("shown", hour === null ? accent.includes(i) : i === hour);
        ray.classList.toggle("faded", hour !== null && i !== hour);
      });
    draw(null);
    return {
      own: true,
      locate({ clientX, clientY }) {
        const { left, top, width } = svg.getBoundingClientRect();
        const [x, y] = [clientX - left - width / 2, clientY - top - width / 2];
        if (Math.hypot(x, y) > width * 0.56) return null;
        return (Math.round((Math.atan2(x, -y) / (2 * Math.PI)) * 24) + 24) % 24;
      },
      say: (hour) => ({ number: t.hours[hour], prefix: t.exact === false ? "~" : undefined, suffix: undefined, words: fill(say.at_hour, { unit: unitOf(t, t.hours[hour]), hour: `${hour}:00` }) }),
      draw,
    };
  },

  /** Drawn for this board alone, and still. One that moves or knows the months goes into own.js: reference/own-tiles.md. */
  custom(t, box) {
    box.innerHTML = t.svg;
  },
};
