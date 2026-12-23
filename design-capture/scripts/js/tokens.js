// Body statements only — common.py appends this after reveal.js inside
// one async function, so the page is already fully revealed when this runs.
// Returns a JSON object describing the page's design system.

// Colour normalisation. Chrome returns computed colours in whatever space the
// author used — Tailwind v4 ships oklch(), design systems ship lab() and
// color(display-p3 …). Regex-per-format is a losing game, so paint the value
// onto a 1x1 canvas and read the pixel back: the browser converts anything it
// can parse, including named colours and every modern colour space.
const _cvs = document.createElement('canvas');
_cvs.width = _cvs.height = 1;
const _ctx = _cvs.getContext('2d', { willReadFrequently: true });
const _colorCache = new Map();

const parseColor = (c) => {
  const key = String(c);
  if (_colorCache.has(key)) return _colorCache.get(key);
  let res = null;
  try {
    // Assigning an INVALID colour leaves fillStyle untouched, which would make
    // "2s" or "16 / 9" read back as opaque black. Assign against two different
    // sentinels: a real colour normalises to the same string both times, junk
    // just keeps whichever sentinel preceded it.
    _ctx.fillStyle = '#010203';
    _ctx.fillStyle = key;
    const probe1 = _ctx.fillStyle;
    _ctx.fillStyle = '#040506';
    _ctx.fillStyle = key;
    const probe2 = _ctx.fillStyle;
    if (probe1 !== probe2) { _colorCache.set(key, null); return null; } // not a colour

    _ctx.clearRect(0, 0, 1, 1);
    _ctx.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = _ctx.getImageData(0, 0, 1, 1).data;
    res = { r, g, b, a: a / 255 };
  } catch (e) {}
  _colorCache.set(key, res);
  return res;
};

// Fully transparent values carry no design information — they'd otherwise top
// the tables, since a 0-alpha overlay can cover the whole page.
const isInvisible = (c) => {
  const p = parseColor(c);
  return !p || p.a < 0.04;
};

const toHex = (c) => {
  const p = parseColor(c);
  if (!p) return String(c);
  const hex = '#' + [p.r, p.g, p.b].map((n) => n.toString(16).padStart(2, '0')).join('');
  return p.a < 0.999 ? `${hex} @ ${Math.round(p.a * 100)}%` : hex;
};
const bump = (o, k, n) => { if (k) o[k] = (o[k] || 0) + (n || 1); };
const top = (o, n) => Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, n)
  .map(([k, v]) => ({ value: k, weight: Math.round(v) }));

// ------------------------------------------------- CSS custom properties
// Modern sites (Tailwind v4, shadcn, any design-token setup) publish their
// entire palette and scale here. Highest-signal single source on the page.
const rootVars = {};
for (const sheet of document.styleSheets) {
  let rules;
  try { rules = sheet.cssRules; } catch (e) { continue; } // cross-origin sheet
  if (!rules) continue;
  const walk = (list) => {
    for (const rule of list) {
      if (rule.cssRules) { walk(rule.cssRules); continue; } // @media, @supports, @layer
      const sel = rule.selectorText;
      if (!sel || !rule.style) continue;
      if (!/(^|,)\s*(:root|html|body|\.dark|\.light|\[data-theme|:host)/.test(sel)) continue;
      for (const prop of rule.style) {
        if (prop.startsWith('--')) {
          const v = rule.style.getPropertyValue(prop).trim();
          if (v && v.length < 120) rootVars[prop] = v;
        }
      }
    }
  };
  try { walk(rules); } catch (e) {}
}

// Fallback: sites that serve CSS from a CDN hit a cross-origin SecurityError on
// .cssRules above, so the loop yields nothing. computedStyleMap() reads the
// resolved custom properties straight off the element instead — no sheet access.
if (Object.keys(rootVars).length === 0) {
  for (const el of [document.documentElement, document.body]) {
    try {
      for (const [prop, val] of el.computedStyleMap()) {
        if (!prop.startsWith('--')) continue;
        const v = String(val).trim();
        if (v && v.length < 120 && !(prop in rootVars)) rootVars[prop] = v;
      }
    } catch (e) {}
  }
}

// Resolve the colour-valued variables to hex so the token sheet is readable —
// "oklch(0.708 0 0)" tells you nothing at a glance, "#a1a1a1" does.
const rootVarHex = {};
for (const [k, v] of Object.entries(rootVars)) {
  const p = parseColor(v);
  if (p) rootVarHex[k] = toHex(v);
}

// Tailwind v4 pads every shadow with four transparent zeros. Keep what you can see.
const seenShadow = (v) => v.split(/,(?![^(]*\))/).map((x) => x.trim())
  .filter((x) => { const c = x.match(/[a-z-]+\([^)]*\)|#[0-9a-f]+/i); return !(c && isInvisible(c[0])) && !/0px 0px 0px 0px/.test(x); })
  .map((x) => x.replace(/[a-z-]+\([^)]*\)/i, (c) => toHex(c).replace(/^(#\w+) @ (\d+)%$/, (_, h, a) => h + Math.round(a * 2.55).toString(16).padStart(2, '0')))).join(', ');

// Closed accordions and menus keep their text in the page at zero height.
const shut = new Map();
const isShut = (el) => {
  if (!el || el === document.body) return false;
  if (shut.has(el)) return shut.get(el);
  const c = getComputedStyle(el);
  const v = (/hidden|clip/.test(c.overflowY + c.overflowX) && (el.clientHeight < 2 || el.clientWidth < 2)) || parseFloat(c.opacity) < 0.05 || isShut(el.parentElement);
  shut.set(el, v);
  return v;
};
const bigType = {};

// ------------------------------------------------------- computed-style walk
const fonts = {}, textColors = {}, bgColors = {}, radii = {}, typeScale = {},
      gaps = {}, shadows = {}, borders = {}, widths = {}, actions = {};
let elementCount = 0, twHits = 0, classTokens = 0;

for (const el of document.querySelectorAll('body *')) {
  const cs = getComputedStyle(el);
  if (cs.display === 'none' || cs.visibility === 'hidden') continue;
  if (parseFloat(cs.opacity) < 0.05) continue;
  const r = el.getBoundingClientRect();
  const area = Math.max(0, r.width) * Math.max(0, r.height);
  if (area === 0) continue;
  elementCount++;

  // Tailwind heuristic — sample class tokens as we go
  if (typeof el.className === 'string' && el.className) {
    for (const c of el.className.split(/\s+/)) {
      if (!c) continue;
      classTokens++;
      if (/^(sm:|md:|lg:|xl:|2xl:|hover:|focus:|active:|group-hover:|dark:)*(flex|grid|hidden|block|inline-flex|relative|absolute|sticky|w-|h-|min-h-|max-w-|p[xytblrse]?-|m[xytblrse]?-|text-|bg-|border|rounded|gap-|font-|items-|justify-|space-[xy]-|z-|shadow|opacity-|tracking-|leading-|overflow-|transition|duration-)/.test(c)) twHits++;
    }
  }

  // Direct text only — otherwise every wrapper inherits its children's text
  let textLen = 0;
  for (const n of el.childNodes) if (n.nodeType === 3) textLen += n.textContent.trim().length;

  if (textLen > 0 && !isShut(el)) {
    bump(fonts, cs.fontFamily, textLen);
    if (!isInvisible(cs.color)) bump(textColors, cs.color, textLen);
    const px = Math.round(parseFloat(cs.fontSize));
    const lh = parseFloat(cs.lineHeight) / parseFloat(cs.fontSize);
    const ls = parseFloat(cs.letterSpacing) / parseFloat(cs.fontSize);
    bump(typeScale, `${px}px · ${cs.fontWeight} · lh ${lh ? lh.toFixed(2) : 'normal'}${ls ? ` · ls ${ls.toFixed(3)}em` : ''}`, textLen);
    if (px >= 26) {
      const k = `${px}px · ${cs.fontWeight} · lh ${lh ? lh.toFixed(2) : 'normal'}${ls ? ` · ls ${ls.toFixed(3)}em` : ''} · ${cs.fontFamily.split(',')[0].replace(/["']/g, '')}`;
      const hit = bigType[k] || (bigType[k] = { value: k, px, uses: 0, sample: '' });
      hit.uses++;
      if (hit.sample.length < 40) hit.sample = (hit.sample + ' ' + el.textContent.trim()).trim().slice(0, 60);
    }
  }

  const bg = cs.backgroundColor;
  if (bg && bg !== 'transparent' && !isInvisible(bg)) bump(bgColors, bg, area / 1000);
  if (cs.backgroundImage && /gradient/.test(cs.backgroundImage) && cs.backgroundImage.length < 200) {
    bump(bgColors, cs.backgroundImage, area / 1000);
  }
  // What the site paints on the things you click: this is where the accent lives.
  if (el.matches('button, a, [role="button"], input[type="submit"]') && bg && !isInvisible(bg) && area < 60000) {
    bump(actions, `${toHex(bg)} / text ${toHex(cs.color)} / radius ${parseFloat(cs.borderRadius) >= 9990 ? 'pill' : cs.borderRadius} / pad ${cs.padding}`, 1);
  }
  if (cs.borderRadius && cs.borderRadius !== '0px') {
    // Tailwind's `rounded-full` is calc(infinity * 1px), which computes to
    // 3.35544e+07px — meaningless as a token, so name it what it is.
    const rad = parseFloat(cs.borderRadius) >= 9990 ? '9999px (pill)' : cs.borderRadius;
    bump(radii, rad, 1);
  }
  if (cs.boxShadow !== 'none' && !isShut(el)) bump(shadows, seenShadow(cs.boxShadow).slice(0, 300), 1);
  if (cs.borderTopWidth !== '0px' && cs.borderTopStyle !== 'none') {
    bump(borders, `${cs.borderTopWidth} ${cs.borderTopStyle} ${toHex(cs.borderTopColor)}`, 1);
  }
  if (/flex|grid/.test(cs.display) && cs.gap && cs.gap !== 'normal' && !/^0px/.test(cs.gap)) {
    bump(gaps, cs.gap, 1);
  }
  // Content container widths — the layout grid, effectively
  if (r.width > 320 && r.height > 80 && el.children.length > 1) {
    bump(widths, `${Math.round(r.width)}px`, 1);
  }
}

// --------------------------------------------------------- loaded webfonts
// The authoritative answer to "what typeface is this" — beats guessing from
// the font-family stack, which lists fallbacks that may never be used.
const loadedFonts = [];
try {
  for (const f of document.fonts) {
    if (f.status === 'loaded') loadedFonts.push(`${f.family} · ${f.weight} · ${f.style}`);
  }
} catch (e) {}

// ------------------------------------------------------------ stack sniffing
const head = document.head.innerHTML;
const sample = document.documentElement.outerHTML.slice(0, 500000);
const stack = [];
const add = (s) => { if (!stack.includes(s)) stack.push(s); };
if (window.__NEXT_DATA__ || document.getElementById('__next') || /\/_next\//.test(sample)) add('Next.js');
if (document.getElementById('__nuxt') || /\/_nuxt\//.test(sample)) add('Nuxt');
if (/data-astro-|astro-island/.test(sample)) add('Astro');
if (/\bsvelte-[a-z0-9]{6}\b/.test(sample)) add('Svelte');
if (document.querySelector('[data-reactroot], [data-reactid]') || window.React) add('React');
if (/wp-content|wp-includes/.test(sample)) add('WordPress');
if (/cdn\.shopify\.com/.test(sample)) add('Shopify');
if (document.querySelector('[data-framer-name], [data-framer-component-type]') || /framerusercontent/.test(sample)) add('Framer');
if (/webflow/i.test(head) || document.documentElement.hasAttribute('data-wf-page')) add('Webflow');
if (window.gsap || /gsap|ScrollTrigger/.test(sample)) add('GSAP');
if (document.querySelector('[data-projection-id]') || /framer-motion|motion-dom/.test(sample)) add('Framer Motion');
if (/lenis|locomotive-scroll/i.test(sample)) add('Smooth scroll (Lenis/Locomotive)');
if (document.querySelector('canvas[data-engine], canvas')) add('canvas');
if (/three\.module|THREE\./.test(sample) || window.THREE) add('Three.js');
if (classTokens > 60 && twHits / classTokens > 0.45) add('Tailwind CSS');
if (document.querySelector('[data-radix-collection-item], [data-radix-popper-content-wrapper]') || /data-radix/.test(sample)) add('Radix UI');

const meta = (n, attr) => {
  const el = document.querySelector(`meta[${attr}="${n}"]`);
  return el ? el.getAttribute('content') : null;
};

// --------------------------------------------------------------- the feel
// Numbers for things people usually describe with adjectives: how much air,
// how big the headline is, how much texture sits in the background.
const VW = window.innerWidth, VH = window.innerHeight;
const pads = [...document.querySelectorAll('section, main > div, body > div > section, footer')].flatMap((e) => {
  const r = e.getBoundingClientRect();
  if (r.height < 200 || r.width < VW * 0.5) return [];
  const c = getComputedStyle(e);
  return [parseFloat(c.paddingTop) || 0, parseFloat(c.paddingBottom) || 0];
}).filter((n) => n > 8).sort((a, b) => a - b);
let textW = 0;
for (const e of document.querySelectorAll('p, h1, h2')) {
  const r = e.getBoundingClientRect();
  // The lines themselves: a heading's box is often far wider than its words.
  if (!r.width || isShut(e)) continue;
  const range = document.createRange();
  range.selectNodeContents(e);
  const lines = [...range.getClientRects()].filter((q) => q.width > 1);
  const w = lines.length ? Math.max(...lines.map((q) => q.right)) - Math.min(...lines.map((q) => q.left)) : 0;
  if (w > textW && w < VW) textW = w;
}
const h1El = document.querySelector('h1');
const h1cs = h1El && getComputedStyle(h1El);
const tex = { gradients: 0, blurred: 0, glass: 0, masks: 0, repeatingImages: 0, blendModes: [] };
let withTransition = 0;
for (const e of document.querySelectorAll('body *')) {
  const er = e.getBoundingClientRect();
  if (er.width * er.height < VW * VH * 0.004 || isShut(e)) continue; // avatars and hidden things aren't atmosphere
  for (const pseudo of [null, '::before', '::after']) {
    const c = getComputedStyle(e, pseudo);
    if (pseudo && (c.content === 'none' || c.content === 'normal')) continue;
    if (/gradient/.test(c.backgroundImage)) tex.gradients++;
    if (/blur/.test(c.filter)) tex.blurred++;
    if (c.backdropFilter && c.backdropFilter !== 'none') tex.glass++;
    if ((c.maskImage || 'none') !== 'none') tex.masks++;
    if (/url\(/.test(c.backgroundImage) && /^repeat/.test(c.backgroundRepeat)) tex.repeatingImages++;
    if (c.mixBlendMode !== 'normal' && !tex.blendModes.includes(c.mixBlendMode)) tex.blendModes.push(c.mixBlendMode);
  }
}
tex.svgNoise = document.querySelectorAll('feTurbulence').length;
const footEl = document.querySelector('footer');
const feel = {
  sectionPadding: { median: Math.round(pads[Math.floor(pads.length / 2)] || 0), max: Math.round(pads[pads.length - 1] || 0) },
  widestTextPx: Math.round(textW),
  edgeAirPct: Math.round((1 - textW / VW) * 100),
  h1: h1cs ? { px: Math.round(parseFloat(h1cs.fontSize)), weight: h1cs.fontWeight,
    lineHeight: +(parseFloat(h1cs.lineHeight) / parseFloat(h1cs.fontSize)).toFixed(2) || null,
    letterSpacingEm: +(parseFloat(h1cs.letterSpacing) / parseFloat(h1cs.fontSize) || 0).toFixed(3),
    align: h1cs.textAlign, family: h1cs.fontFamily.split(',')[0].replace(/["']/g, '') } : null,
  texture: tex,
  footer: footEl ? { heightPx: Math.round(footEl.getBoundingClientRect().height), links: footEl.querySelectorAll('a').length } : null,
};

// ---------------------------------------------------------- @font-face map
// Declared name -> file, so the real name can be read from the file itself.
const faces = [];
const hoverRules = [];
for (const sheet of document.styleSheets) {
  let rules;
  try { rules = sheet.cssRules; } catch (e) { continue; }
  const walk = (list) => {
    for (const rule of list || []) {
      if (rule.constructor.name === 'CSSFontFaceRule') {
        const family = rule.style.getPropertyValue('font-family').replace(/["']/g, '').trim();
        for (const m of rule.style.getPropertyValue('src').matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/g)) {
          try { faces.push({ family, url: new URL(m[1], sheet.href || location.href).href, weight: rule.style.getPropertyValue('font-weight') }); } catch (e) {}
        }
      } else if (rule.selectorText && /:hover/.test(rule.selectorText) && !/autofill|group-hover/.test(rule.selectorText) && rule.style && hoverRules.length < 400) {
        const body = rule.style.cssText;
        if (/transform|translate|scale|shadow|filter|opacity|background|clip-path|mask/.test(body)) hoverRules.push({ selector: rule.selectorText.slice(0, 120), css: body.slice(0, 220) });
      }
      if (rule.cssRules) walk(rule.cssRules);
    }
  };
  try { walk(rules); } catch (e) {}
}

return {
  url: location.href,
  title: document.title,
  description: meta('description', 'name') || meta('og:description', 'property'),
  h1: (document.querySelector('h1')?.innerText || '').trim().slice(0, 300),
  ogImage: meta('og:image', 'property'),
  viewportWidth: window.innerWidth,
  pageHeight: document.documentElement.scrollHeight,
  colorScheme: getComputedStyle(document.documentElement).colorScheme || null,
  stack,
  loadedFonts: loadedFonts.slice(0, 25),
  fontStacks: top(fonts, 8),
  typeScale: top(typeScale, 14),
  bigType: Object.values(bigType).sort((a, b) => b.px - a.px).slice(0, 12),
  textColors: top(textColors, 12).map((x) => ({ ...x, hex: toHex(x.value) })),
  bgColors: top(bgColors, 12).map((x) => ({ ...x, hex: toHex(x.value) })),
  radii: top(radii, 8),
  gaps: top(gaps, 8),
  shadows: top(shadows, 6),
  borders: top(borders, 6),
  containerWidths: top(widths, 8),
  foldText: [...document.querySelectorAll('h1, button, a')].filter((e) => { const r = e.getBoundingClientRect(); return r.top + scrollY < VH && r.width > 40 && r.height > 12; }).map((e) => (e.innerText || '').trim().replace(/\s+/g, ' ')).filter((t) => t && t.length < 90).slice(0, 14),
  actions: top(actions, 8),
  feel,
  faces: faces.slice(0, 200),
  hoverRules: hoverRules.slice(0, 40),
  cssVariables: rootVars,
  cssVariableHex: rootVarHex,
  elementCount,
  revealReport: report,
};
