/* The board: tiles that all answer to one picked month, digits that roll, one tooltip, and the pictures for sharing.
   What is drawn inside a tile is in pictures.js. No dependencies. */

const data = JSON.parse(document.getElementById("wrapped").textContent);
const query = new URLSearchParams(location.search);
const card = query.get("card");
const still = card !== null || query.has("still") || matchMedia("(prefers-reduced-motion: reduce)").matches;
const lang = data.lang;
const say = data.strings;

/* Small tools. */

const esc = (text) =>
  String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const sum = (values) => values.reduce((total, value) => total + (value || 0), 0);
const clamp = (value, least, most) => Math.max(least, Math.min(most, value));
const range = (length, make) => Array.from({ length }, (_, i) => make(i));
const round = (value) => Math.round(value * 1000) / 1000;
/** "{n} of {thing}" with its gaps filled. */
const fill = (text, gaps) => text.replace(/\{(\w+)\}/g, (all, name) => gaps[name] ?? all);

function el(tag, className, html = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.innerHTML = html;
  return node;
}

/** Days are counted in UTC, so no time zone can move one. */
const DAY = 86_400_000;
const dayOf = (iso) => Date.parse(`${iso}T00:00Z`) / DAY;
const JAN1 = dayOf(`${data.year}-01-01`);
const YEAR_DAYS = dayOf(`${data.year + 1}-01-01`) - JAN1;
/** Every day of the year: which month it is in, and which day of that month. */
const DAYS = range(YEAR_DAYS, (i) => {
  const date = new Date((JAN1 + i) * DAY);
  return { i, date, m: date.getUTCMonth(), d: date.getUTCDate(), iso: date.toISOString().slice(0, 10) };
});
const MONTH_DAYS = range(12, (m) => DAYS.filter((day) => day.m === m).length);
const UNTIL = data.until ? clamp(dayOf(data.until) - JAN1, 0, YEAR_DAYS - 1) : YEAR_DAYS - 1;

const names = (month) => {
  const format = new Intl.DateTimeFormat(lang, { month, timeZone: "UTC" });
  return range(12, (m) => format.format(new Date(Date.UTC(data.year, m, 1))));
};
const MONTHS = (() => {
  const short = names("short").map((name) => name.replace(".", ""));
  // Three letters, as "Sept" is too wide for a column, or four where three do not tell June from July.
  const letters = [3, 4, 9].find((n) => new Set(short.map((name) => name.slice(0, n))).size === 12) ?? 9;
  return {
    long: names("long"),
    short: short.map((name) => name.slice(0, letters)),
    narrow: names("narrow").map((name, m) => (name.length > 1 ? String(m + 1) : name)),
  };
})();
const dayMonth = new Intl.DateTimeFormat(lang, { day: "numeric", month: "long", timeZone: "UTC" });
const number = new Intl.NumberFormat(lang, { maximumFractionDigits: 2 });
const compact = new Intl.NumberFormat(lang, { notation: "compact", maximumFractionDigits: 1 });
const amount = (tile, value) => `${tile.prefix ?? ""}${number.format(value)}${tile.suffix ?? ""}`;

/** The same numbers for the same words, so nothing jumps between two visits. */
function seeded(text) {
  let seed = [...text].reduce((hash, c) => (Math.imul(hash, 31) + c.codePointAt(0)) | 0, 7);
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The tooltip. `at` is in the window's pixels, and it stays inside the window. */
const tip = {
  node: null,
  show(html, at, legend = false) {
    this.node ??= document.querySelector(".page").appendChild(el("div", "tip"));
    this.node.innerHTML = html;
    this.node.className = `tip on${legend ? " legend" : ""}`;
    const { offsetWidth: width, offsetHeight: height } = this.node;
    const page = this.node.offsetParent.getBoundingClientRect();
    const x = clamp(at.x - width / 2, 8, document.documentElement.clientWidth - width - 8);
    const y = at.y - height - 8 < 4 ? at.y + (at.below ?? 24) : at.y - height - 8;
    this.node.style.transform = `translate(${Math.round(x - page.left)}px, ${Math.round(y - page.top)}px)`;
  },
  hide() {
    this.node?.classList.remove("on");
  },
  get on() {
    return this.node?.classList.contains("on");
  },
};
const above = (node) => {
  const { left, width, top, height } = node.getBoundingClientRect();
  return { x: left + width / 2, y: top, below: height + 8 };
};

/* The number of a tile. Its digits roll to the next one, unless the months fly by under the pointer. */

const TIMING = { duration: 900, easing: "cubic-bezier(0.3, 0.55, 0.05, 1)" };
const FADE = { duration: 450, easing: "ease-out" };
/** From one digit to the next on a strip, in em. Also in the CSS. */
const LINE = 1.28;
/** Changes faster than this, in ms, are somebody moving across the months. */
const HURRY = 150;

/** A digit, or a sign in one piece. The key is its place in the number, so a digit rolls to the next one there. */
function split({ number: value, prefix, suffix, decimals }) {
  const format = new Intl.NumberFormat(lang, {
    minimumFractionDigits: decimals ?? 0,
    maximumFractionDigits: decimals ?? 2,
  });
  const chars = format
    .formatToParts(value)
    .flatMap(({ type, value }) =>
      (type === "integer" || type === "fraction" ? [...value] : [value]).map((text) => ({ type, text })),
    );
  if (prefix) chars.unshift({ type: "prefix", text: prefix });
  if (suffix) chars.push({ type: "suffix", text: suffix });
  let place = chars.filter(({ type }) => type === "integer").length;
  const seen = {};
  return chars.map(({ type, text }) => {
    if (type === "integer") place--;
    const n = type === "integer" || type === "group" ? place : (seen[type] = (seen[type] ?? 0) + 1);
    return { key: type + n, text, digit: type === "integer" || type === "fraction" };
  });
}

class Figure {
  constructor(saying) {
    this.node = el("span", "figure");
    this.node.setAttribute("role", "img");
    this.moves = new Map();
    this.at = -Infinity;
    this.set(saying);
  }

  /** Where the middle of every character is. */
  middles() {
    const middles = new Map();
    this.chars?.forEach(({ key }, i) => {
      const { offsetLeft, offsetWidth } = this.node.children[i];
      middles.set(key, offsetLeft + offsetWidth / 2);
    });
    return middles;
  }

  stop() {
    for (const end of [...this.moves.values()]) end();
  }

  start(key, animation, clean) {
    const end = () => {
      animation.cancel();
      clean?.();
      if (this.moves.get(key) === end) this.moves.delete(key);
    };
    animation.onfinish = end;
    this.moves.set(key, end);
  }

  /** Rolls to a digit from `by` digits before it. */
  spin(key, char, to, by) {
    const from = to - by;
    const first = Math.min(from, to);
    const strip = el("span", "strip");
    strip.textContent = range(Math.abs(by) + 1, (i) => (((first + i) % 10) + 10) % 10).join("\n");
    char.append(strip);
    char.classList.add("rolling");
    const at = (digit) => `translateY(${(first - digit) * LINE}em)`;
    this.start(key, strip.animate({ transform: [at(from), at(to)] }, TIMING), () => {
      strip.remove();
      char.classList.remove("rolling");
    });
  }

  set(saying) {
    const chars = saying.text ? [{ key: "text", text: saying.text }] : split(saying);
    const said = chars.map(({ text }) => text).join("");
    if (said === this.said) return;
    const now = performance.now();
    const rolls = this.said && !still && now - this.at > HURRY && !saying.text;
    const before = rolls && { chars: this.chars, value: this.value, middles: this.middles() };
    this.stop();
    Object.assign(this, { chars, said, value: saying.number, at: now });
    this.node.setAttribute("aria-label", said);
    this.node.replaceChildren(
      ...chars.map(({ text }) => {
        const char = el("span", "char");
        char.textContent = text;
        return char;
      }),
      el("span", "gone"),
    );
    this.fit();
    if (rolls) this.roll(before);
  }

  roll(before) {
    const trend = Math.sign(this.value - before.value);
    const are = this.middles();
    const digits = new Map(before.chars.map(({ key, text }) => [key, Number(text)]));
    const turn = (from, to) => ((to - from) * trend < 0 ? to - from + 10 * trend : to - from);
    // From the right, so what is new comes in with its neighbour there, and what is gone leaves with it.
    let along = 0;
    for (let i = this.chars.length - 1; i >= 0; i--) {
      const { key, text, digit } = this.chars[i];
      const char = this.node.children[i];
      const was = before.middles.get(key);
      if (was !== undefined) along = was - are.get(key);
      if (Math.abs(along) > 0.1)
        this.start(`${key} x`, char.animate({ transform: [`translateX(${along}px)`, "none"] }, TIMING));
      if (was === undefined) char.animate({ opacity: [0, 1] }, FADE);
      const by = digit ? turn(digits.get(key) ?? 0, Number(text)) : 0;
      if (by) this.spin(key, char, Number(text), by);
    }
    along = 0;
    const gone = this.node.lastElementChild;
    const start = gone.offsetLeft;
    for (const { key, text } of [...before.chars].reverse()) {
      const was = before.middles.get(key);
      if (are.has(key)) {
        along = are.get(key) - was;
        continue;
      }
      const char = el("span", "char");
      char.textContent = text;
      gone.append(char);
      char.style.left = `${was - char.offsetWidth / 2 - start}px`;
      char.animate({ transform: ["none", `translateX(${along}px)`] }, TIMING);
      this.start(`${key} gone`, char.animate({ opacity: [1, 0] }, { ...FADE, fill: "forwards" }), () => char.remove());
    }
  }

  /** A long number gets smaller, so it never runs into the logo. */
  fit() {
    const room = this.node.parentElement?.clientWidth - (this.beside ?? 0);
    if (!(room > 0)) return;
    this.node.style.fontSize = "";
    this.node.classList.remove("long");
    const size = parseFloat(getComputedStyle(this.node).fontSize);
    // The padding on the left hangs outside.
    const wide = this.node.offsetWidth - size / 2;
    const fits = (size * room) / wide;
    const long = Boolean(this.chars.length === 1 && fits < 24);
    this.node.classList.toggle("long", long);
    this.node.style.maxWidth = long ? `${room + 12}px` : "";
    if (wide > room) this.node.style.fontSize = `${long ? 24 : Math.max(16, fits)}px`;
  }
}

/* The tiles. */

const tiles = [];
let month = null;
let lastPicked = 0;

function pick(next) {
  if (next === month) return;
  month = next;
  for (const tile of tiles) tile.update();
  if (next !== null) lastPicked = next;
  const keys = document.querySelector(".keys");
  keys?.setAttribute("aria-valuenow", lastPicked + 1);
  keys?.setAttribute("aria-valuetext", spoken(lastPicked));
}

const plural = new Intl.PluralRules(lang);
/** What is counted, in the form that goes with the number. A language with more than two of them gives them all:
 *  {"one": "смена", "few": "смены", "many": "смен"}. */
function unitOf({ unit = "", unit_one }, value) {
  if (typeof unit === "object") return unit[plural.select(value)] ?? unit.other ?? unit.many ?? "";
  return value === 1 ? (unit_one ?? unit) : unit;
}

/** What a tile with months says about one: "contributions in March". */
const monthWords = (t, value, m) =>
  fill(t.month_words ?? say.in_month, { unit: unitOf(t, value) || t.words, month: MONTHS.long[m] });

const ARROW =
  "M13.2 5.3a1 1 0 0 1 1.4 0l6 6a1 1 0 0 1 0 1.4l-6 6a1 1 0 0 1-1.4-1.4l4.3-4.3H4a1 1 0 1 1 0-2h13.5l-4.3-4.3a1 1 0 0 1 0-1.4z";

class Tile {
  constructor(t, i) {
    this.t = t;
    this.node = el("figure", `tile k-${t.kind}${t.wide ? " wide" : ""}${t.tall ? " tall" : ""}`);
    this.node.id = `tile-${i + 1}`;
    const { number, text, prefix, suffix, decimals, words } = t;
    // Said as what it is when it was measured by eye. "total": the months were, but not their sum.
    this.base = { number, text, prefix: t.exact === false ? `~${prefix ?? ""}` : prefix, suffix, decimals, words };
    this.figure = new Figure(this.base);
    this.words = el("span", "words");
    this.words.textContent = words ?? "";
    const caption = el("figcaption");
    caption.append(this.figure.node, this.words);
    this.node.append(caption);

    const marks = [...(t.marks ?? []), ...(t.link ? [{ box: "0 0 24 24", d: ARROW }] : [])];
    if (marks.length) {
      const drawn = marks.map(({ box, d }) => `<svg viewBox="${esc(box)}" aria-hidden="true"><path d="${esc(d)}"/></svg>`);
      this.node.append(el("div", "logos", drawn.join("")));
    }

    if (t.kind !== "list") {
      this.chart = el("div", "chart");
      this.chart.setAttribute("aria-hidden", "true");
      this.node.append(this.chart);
      this.picture = pictures[t.kind](t, this.chart, this) ?? {};
      if (this.picture.locate) this.listen(this.chart);
    }
    if (t.list) this.node.append(rows(t));
    if (t.note) {
      const note = el("p", "note");
      note.textContent = t.note;
      this.node.append(note);
    }
    if (t.link) {
      const go = el("a", "go");
      go.href = t.link;
      go.setAttribute("aria-label", `${this.figure.said} ${words ?? ""}`);
      this.node.append(go);
      // The link lies over the picture, and the picture still wants the pointer.
      if (this.picture?.locate) this.listen(go);
    }
    if (!still && !data.looks) this.node.classList.add("waiting");
  }

  listen(on) {
    const { picture } = this;
    const to = (event) => {
      const found = picture.locate(event);
      if (picture.own) this.update(found);
      else pick(found);
    };
    this.leave = () => {
      picture.leave?.();
      if (picture.own) this.update(null);
      else pick(null);
    };
    // Leaves the focus on the keyboard's slider. Losing it would let go of the month this press picks.
    if (on === this.chart) on.addEventListener("mousedown", (event) => event.preventDefault());
    on.addEventListener("pointerdown", to);
    on.addEventListener("pointermove", to);
    on.addEventListener("pointerleave", (event) => event.pointerType === "mouse" && this.leave());
    // The finger turned out to be scrolling the page.
    on.addEventListener("pointercancel", this.leave);
  }

  /** `own` is what is picked in a picture that has no months. */
  update(own = null) {
    const { picture = {} } = this;
    if (!picture.draw) return;
    const at = picture.own ? own : month;
    const has = at !== null && (picture.has?.(at) ?? true);
    const saying = has ? { ...this.base, text: undefined, ...picture.say(at) } : this.base;
    this.figure.set(saying);
    this.words.textContent = saying.words ?? "";
    this.node.classList.toggle("quiet", at !== null && !has);
    picture.draw(has ? at : null);
  }
}

/** Rows with a bar as long as their number. */
function rows(t) {
  const most = Math.max(...t.list.map(({ value }) => value ?? 0));
  const drawn = t.list.map(({ name, value, text, href }, i) => {
    const what = href
      ? `<a class="what" href="${esc(href)}" target="_blank" rel="noreferrer">${esc(name)}</a>`
      : `<span class="what">${esc(name)}</span>`;
    const much = text ?? (value === undefined ? "" : value >= 10_000 ? compact.format(value) : number.format(value));
    const bar =
      value === undefined
        ? ""
        : `<i style="width:${round((value / most) * 100)}%;animation-delay:${i * 60}ms"></i>`;
    return `<li>${what}<span class="much">${esc(much)}</span>${bar}</li>`;
  });
  return el("ul", "rows", drawn.join(""));
}

/* The keyboard's way to pick a month, for all the tiles at once, and the same months as a table. */

const withMonths = () => tiles.filter(({ picture }) => picture?.months);
const told = ({ t, picture }, m) => {
  const value = picture.months[m];
  return value === null || value === undefined ? null : `${amount(t, value)} ${unitOf(t, value) || t.words}`;
};
const spoken = (m) =>
  `${MONTHS.long[m]}: ${withMonths()
    .map((tile) => told(tile, m))
    .filter(Boolean)
    .join(", ")}`;

function keyboard() {
  const keys = el("div", "keys");
  const set = (attributes) =>
    Object.entries(attributes).forEach(([name, value]) => keys.setAttribute(name, value));
  set({ role: "slider", tabindex: 0, "aria-label": say.month, "aria-valuemin": 1, "aria-valuemax": 12 });
  set({ "aria-valuenow": 1, "aria-valuetext": spoken(0) });
  keys.addEventListener("keydown", (event) => {
    if (event.key === "Escape") return pick(null);
    const now = month ?? lastPicked;
    const next = { ArrowRight: now + 1, ArrowUp: now + 1, ArrowLeft: now - 1, ArrowDown: now - 1, Home: 0, End: 11 };
    if (!(event.key in next)) return;
    event.preventDefault();
    pick(clamp(next[event.key], 0, 11));
  });
  keys.addEventListener("focus", () => keys.matches(":focus-visible") && pick(month ?? lastPicked));
  keys.addEventListener("blur", () => pick(null));
  return keys;
}

function table() {
  const shown = withMonths();
  const top = shown.map(({ t }) => `<th scope="col">${esc(unitOf(t, 100) || t.words)}</th>`).join("");
  const body = MONTHS.long.map((name, m) => {
    const cells = shown.map(({ t, picture }) => {
      const value = picture.months[m];
      return `<td>${value === null || value === undefined ? "" : esc(amount(t, value))}</td>`;
    });
    return `<tr><th scope="row">${esc(name)}</th>${cells.join("")}</tr>`;
  });
  return el(
    "div",
    "sr-only",
    `<table><caption>${esc(data.year)}</caption><thead><tr><th scope="col">${esc(say.month)}</th>${top}</tr></thead><tbody>${body.join("")}</tbody></table>`,
  );
}

/* The page. */

/** Loops of a pen. Everybody's are a little different, because they come from their name. */
function loops(count, width, lead = 0) {
  const random = seeded(data.name + data.year);
  const size = lead ? 11 : 5.4;
  const floor = 2 * size + 2.4;
  const pitch = (width - 2 * lead - 14) / count;
  const line = (from, wave) => range(14, (i) => [from + (i / 13) * lead, floor + Math.sin(i / 2.6) * wave]);
  const points = lead ? line(0, 0.6) : [[0, floor]];
  const sizes = range(count, () => [size * (0.8 + random() * 0.3), 0.9 + random() * 0.4]);
  const steps = count * 24;
  for (let s = 0; s <= steps; s++) {
    const turn = (s / steps) * count;
    // The size changes along the way, or the pen would jump from one loop to the next.
    const at = clamp(turn - 0.5, 0, count - 1);
    const [a, b] = [sizes[Math.floor(at)], sizes[Math.ceil(at)]];
    const mix = (n) => a[n] + (b[n] - a[n]) * (at % 1);
    const angle = turn * 2 * Math.PI;
    points.push([lead + 7 + turn * pitch + Math.sin(angle) * mix(0) * mix(1), floor - (1 - Math.cos(angle)) * mix(0)]);
  }
  points.push(...(lead ? line(width - lead, -0.6) : [[width, floor]]));
  // A smooth curve through the middles between the points.
  let d = `M${round(points[0][0])} ${round(points[0][1])}`;
  for (let i = 1; i < points.length - 1; i++) {
    const [x, y] = points[i];
    const [nextX, nextY] = points[i + 1];
    d += `Q${round(x)} ${round(y)} ${round((x + nextX) / 2)} ${round((y + nextY) / 2)}`;
  }
  d += `L${width} ${floor}`;
  return `<svg class="loops${lead ? " close" : ""}" viewBox="0 0 ${width} ${floor + 1}" aria-hidden="true"><path d="${d}"/></svg>`;
}

const head = () => `<h1>${esc(data.title)}</h1>${data.lede ? `<p class="lede">${esc(data.lede)}</p>` : ""}`;
const nameTag = () => `<div class="name${data.hand ? " hand" : ""}">${esc(data.name)}</div>`;
const link = ({ label, href }) => `<a href="${esc(href)}">${esc(label)}</a>`;
const site = (data.url ?? "").replace(/^https?:\/\/(www\.)?|\/$/g, "");
const allTiles = data.sections.flatMap(({ tiles }) => tiles);

/** Puts a tile on the page. Its picture and number need to be there to be measured. */
function put(t, into, i = tiles.length) {
  const tile = new Tile(t, i);
  tiles.push(tile);
  into.append(tile.node);
  // A wide logo and a square one get the same weight.
  for (const logo of tile.node.querySelectorAll(".logos svg")) {
    const { x, y, width, height } = logo.getBBox();
    const high = Math.min(22, Math.sqrt((22 * 22 * height) / width));
    logo.setAttribute("viewBox", `${x} ${y} ${width} ${height}`);
    logo.style.cssText = `width:${round((high * width) / height)}px;height:${round(high)}px`;
  }
  const logos = tile.node.querySelector(".logos");
  if (logos) tile.figure.beside = logos.offsetWidth + 14;
  tile.figure.fit();
  return tile;
}

function wholePage() {
  const column = document.querySelector(".page").appendChild(el("main", "column"));
  const years = [...(data.years ?? []), { label: String(data.label ?? data.year) }]
    .sort((a, b) => String(a.label).localeCompare(String(b.label)))
    .map((year) => (year.href ? link(year) : `<span aria-current="page">${esc(year.label)}</span>`));
  const links = data.links?.length ? `<nav class="links">${data.links.map(link).join("")}</nav>` : "";
  column.innerHTML = `<header><div class="top">${nameTag()}${links}</div>${
    years.length > 1 ? `<nav class="years">${years.join("")}</nav>` : ""
  }${head()}</header>`;

  const board = column.appendChild(el("div", "board"));
  data.sections.forEach((section, i) => {
    const title = section.name ? `<h2>${esc(section.name)}</h2>` : "";
    if (title || i) board.append(el("div", "section", (i ? loops(5, 106) : "") + title));
    for (const t of section.tiles) put(t, board);
  });
  if (withMonths().length) {
    board.prepend(keyboard());
    column.append(table());
  }

  const credit = data.credit ? `<a href="${esc(data.credit)}">${esc(say.credit)}</a>` : "";
  const last = data.footnote || credit ? `<div class="foot"><span>${esc(data.footnote)}</span>${credit}</div>` : "";
  column.append(el("footer", "", loops(4, 640, 240) + last));

  // A finger leaves what it picked on the page. Touching anything else lets go of it.
  let touched = null;
  document.addEventListener("pointerdown", (event) => {
    const on = event.target.closest?.(".tile");
    if (on !== touched) tip.hide();
    touched = on;
    for (const tile of tiles) {
      if (!tile.leave || tile.node === on) continue;
      if (tile.picture?.own) tile.update(null);
      tile.picture?.leave ? tile.picture.leave() : tile.picture?.locate || tile.leave();
    }
    if (!tiles.some((tile) => tile.node === on && tile.picture?.months)) pick(null);
    // Before the tile itself hears of it, and shows what was touched.
  }, true);

  if (still) return;
  const seen = new IntersectionObserver(
    (entries) => {
      for (const { isIntersecting, target } of entries) {
        if (!isIntersecting) continue;
        target.classList.remove("waiting");
        seen.unobserve(target);
      }
    },
    { threshold: 0.15 },
  );
  tiles.forEach(({ node }) => seen.observe(node));
}

/** The pictures for sharing, each as large as the window: og, poster, title, the number of a tile, or all. */
function cards() {
  const root = document.documentElement;
  const page = document.querySelector(".page");
  root.classList.add("card");
  const column = () => page.appendChild(el("main", "column"));
  const year = `<span style="color:var(--mid)">${esc(data.label ?? data.year)}</span>`;
  const foot = () => el("div", "foot", `<span></span><span>${esc(site)}</span>`);

  const title = () => {
    const on = column();
    on.classList.add("title");
    on.innerHTML = `<div class="top">${nameTag()}${year}</div><div class="middle">${head()}</div>${loops(4, 640, 240)}`;
    on.append(foot());
  };
  const alone = (t, i) => {
    const on = column();
    on.innerHTML = `<div class="top">${nameTag()}${year}</div>`;
    const board = on.appendChild(el("div", "board middle"));
    board.style.gridTemplateColumns = "minmax(0, 1fr)";
    put({ ...t, link: undefined }, board, i);
    on.append(foot());
    // The tallest get a little smaller.
    const room = on.lastElementChild.offsetTop - on.firstElementChild.offsetTop - on.firstElementChild.offsetHeight - 24;
    const over = on.scrollHeight - on.clientHeight;
    const high = board.offsetHeight;
    if (over > 0 || high > room) board.style.zoom = Math.min(1, (high - over - 24) / high);
  };

  if (card !== "og" && card !== "poster") {
    root.classList.add("phone");
    if (card === "title" || card === "all") title();
    if (card === "all") allTiles.forEach(alone);
    else if (allTiles[card - 1]) alone(allTiles[card - 1], card - 1);
    return;
  }

  const og = card === "og";
  const on = column();
  page.style.cssText = "display:flex;justify-content:center";
  on.style.cssText = `width:720px;padding:${og ? "46px 40px 0" : "44px 40px 34px"}`;
  on.innerHTML = (og ? "" : `<div class="top">${nameTag()}${year}</div>`) + head();
  const board = on.appendChild(el("div", "board"));
  const end = innerHeight - (og ? 36 : 74);
  const { top } = board.getBoundingClientRect();
  const add = (i) => put({ ...allTiles[i], link: undefined }, board, i);
  const drop = () => tiles.pop().node.remove();
  const over = (room = end) => top + board.offsetHeight > room;
  const every = allTiles.map((_, i) => i);
  const chosen = (data.share?.[card] ?? []).map((n) => n - 1).filter((i) => allTiles[i]);

  if (chosen.length) {
    // What was asked for is there, if need be a little smaller.
    chosen.forEach(add);
    while (tiles.length > 1 && over(top + (end - top) / (og ? 0.5 : 0.68))) drop();
  } else {
    // As many as fit under the title. For a link one across is best, or two beside each other.
    const order = og ? [...every.filter((i) => allTiles[i].wide), ...every.filter((i) => !allTiles[i].wide)] : every;
    for (const i of order) {
      add(i);
      if (over()) drop();
      else if (og && (allTiles[i].wide || tiles.length === 2)) break;
    }
    if (!tiles.length) add(order[0]);
  }
  // Too tall to lie under the title of a link: beside it.
  if (og && over() && !tiles[0].t.wide) {
    while (tiles.length > 1) drop();
    const text = el("div");
    text.append(...[...on.children].filter((node) => node !== board));
    on.prepend(text);
    on.style.cssText = "display:grid;grid-template-columns:minmax(0,1fr) auto;gap:44px;align-items:center;width:864px;padding:0 56px";
    board.style.cssText = "grid-template-columns:314px;margin:0";
    board.style.zoom = Math.min(1.25, (innerHeight - 72) / board.offsetHeight);
  }
  // Nothing stands next to a hole.
  const cells = sum(tiles.map(({ t }) => (t.wide || t.tall ? 2 : 1)));
  const single = tiles.findLast(({ t }) => !t.wide && !t.tall);
  if (cells % 2 && single && tiles.length > 1) {
    single.node.classList.add("wide");
    if (over() && !chosen.length) {
      single.node.remove();
      tiles.splice(tiles.indexOf(single), 1);
    }
  }
  // Not one of those asked for goes missing without a word.
  const missing = chosen.filter((i) => !tiles.some(({ node }) => node.id === `tile-${i + 1}`));
  if (missing.length) document.documentElement.dataset.missing = missing.map((i) => i + 1).join(", ");

  if (og) {
    const high = board.offsetHeight;
    if (over() && tiles[0].t.wide) board.style.cssText = `width:640px;zoom:${(end - top) / high}`;
    return;
  }
  // What room is left makes everything larger, and the rest of it goes above and below.
  const used = board.offsetTop + board.offsetHeight - on.offsetTop + 74;
  on.style.zoom = clamp(innerHeight / used, 0.6, 1.18);
  on.style.height = `${innerHeight / on.style.zoom}px`;
  on.querySelector("h1").style.marginTop = "auto";
  board.style.marginBottom = "auto";
  on.append(foot());
}

/** Every look on one page, with the first tiles of the board in each. */
function looks() {
  document.querySelector(".page").remove();
  const all = document.body.appendChild(el("div", "looks"));
  const singles = allTiles.filter(({ wide, tall }) => !wide && !tall).slice(0, 2);
  const shown = [allTiles.find(({ wide }) => wide), ...singles].filter(Boolean);
  data.looks.forEach((look, i) => {
    const page = all.appendChild(el("section", "page"));
    page.dataset.look = look.id;
    const column = page.appendChild(el("div", "column"));
    column.innerHTML = `<div class="tag"><b>${i + 1}. ${esc(look.id)}</b><span>${esc(look.about)}</span></div>${nameTag()}${head()}`;
    const board = column.appendChild(el("div", "board"));
    for (const t of shown) put(t, board);
  });
}

/** For shoot.py check: what does not fit at this width. */
function check() {
  const wide = document.documentElement.clientWidth;
  const found = [];
  if (document.documentElement.scrollWidth > wide)
    found.push(`the page is ${document.documentElement.scrollWidth}px wide in a window of ${wide}px`);
  for (const { node, t } of tiles) {
    const where = `${node.id} (${t.kind}, "${t.words ?? t.text ?? ""}")`;
    const box = node.getBoundingClientRect();
    const logos = node.querySelector(".logos")?.getBoundingClientRect();
    const figure = node.querySelector(".figure").getBoundingClientRect();
    if (logos && figure.right > logos.left + 1) found.push(`${where}: the number runs into the logo`);
    const parts = ".label, .words, .chart svg, .shelf, .stamps > *, .versus > *, .rows li, .when span";
    for (const part of node.querySelectorAll(parts)) {
      const { left, right, width } = part.getBoundingClientRect();
      if (!width || (left > box.left - 1 && right < box.right + 1)) continue;
      const what = (part.textContent || part.className.baseVal || part.className).slice(0, 30);
      found.push(`${where}: "${what}" sticks out by ${Math.round(Math.max(box.left - left, right - box.right))}px`);
      break;
    }
    for (const who of node.querySelectorAll(".who, .rows .what"))
      if (who.scrollWidth > who.clientWidth + 1) found.push(`${where}: no room for "${who.textContent}"`);
    const counts = [...node.querySelectorAll(".versus span")].map((count) => count.getBoundingClientRect()).filter(({ width }) => width);
    if (counts.some((a, i) => counts.some((b, j) => j > i && a.left < b.right && b.left < a.right && a.top < b.bottom - 4 && b.top < a.bottom - 4)))
      found.push(`${where}: numbers overlap`);
    const texts = [...node.querySelectorAll(".label, .when span")].map((label) => {
      const text = document.createRange();
      text.selectNodeContents(label);
      return text.getBoundingClientRect();
    });
    const overlap = texts.filter(({ width }) => width).some((a, i, all) => {
      const b = all[i - 1];
      return b && Math.abs(a.top - b.top) < 4 && a.left > b.left && a.left < b.right - 0.5;
    });
    if (overlap) found.push(`${where}: labels overlap`);
  }
  const report = el("pre", "sr-only");
  report.id = "check";
  report.textContent = JSON.stringify({ wide, tiles: tiles.length, found });
  document.body.append(report);
}

async function begin() {
  document.documentElement.classList.toggle("still", still);
  // The digits are measured, so the typeface has to be there.
  await Promise.race([document.fonts.ready, new Promise((done) => setTimeout(done, 1500))]);
  if (data.looks) looks();
  else if (card !== null) cards();
  else wholePage();
  await document.fonts.ready;
  const fit = () => tiles.forEach(({ figure }) => figure.fit());
  fit();
  addEventListener("resize", fit);
  if (query.has("check")) check();
  document.documentElement.dataset.ready = "";
}
