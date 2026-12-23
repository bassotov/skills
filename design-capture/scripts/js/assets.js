// Body statements only — common.py appends this after reveal.js in one
// async function, so the page is fully revealed (lazy images loaded, scroll fired)
// before this runs. Returns a manifest of every visual asset and HOW it's used.
//
// The goal is not just to dump the images. It's to record each asset's ROLE (background / card image / icon /
// decoration / logo) and context, so the folder is a reference, not a pile.

const AVW = window.innerWidth, AVH = window.innerHeight;
const out = [];
const seen = new Map(); // key -> index in out, for dedup + usage counting

function push(rec) {
  const key = rec.svg ? 'svg:' + rec.svg.slice(0, 200) : rec.url;
  if (!key) return;
  if (seen.has(key)) {
    const e = out[seen.get(key)];
    e.count++;
    // keep the largest rendered instance as the representative size
    if (rec.w * rec.h > e.w * e.h) { e.w = rec.w; e.h = rec.h; e.role = rec.role; }
    if (rec.context && !e.context) e.context = rec.context;
    return;
  }
  rec.count = 1;
  seen.set(key, out.length);
  out.push(rec);
}

// Nearest heading / alt / aria text — what this asset sits next to.
function contextOf(el) {
  const alt = el.getAttribute && (el.getAttribute('alt') || el.getAttribute('aria-label') || el.getAttribute('title'));
  if (alt && alt.trim()) return alt.trim().slice(0, 80);
  let node = el;
  for (let up = 0; up < 4 && node; up++) {
    const h = node.querySelector && node.querySelector('h1,h2,h3,h4,figcaption,[class*="title" i]');
    if (h && h.innerText && h.innerText.trim()) return h.innerText.trim().slice(0, 80);
    node = node.parentElement;
  }
  return '';
}

// Classify by rendered role. Order matters — most specific first.
function roleOf(el, w, h, kind, url) {
  const cls = ((el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className) || '') + '';
  const ctx = (cls + ' ' + (el.getAttribute && (el.getAttribute('alt') || '') || '')).toLowerCase();
  const area = w * h;

  if (/logo|brand|wordmark/.test(ctx)) return 'logo';
  if (kind === 'bg' && w >= AVW * 0.75 && h >= AVH * 0.5) return 'background';
  if (kind === 'bg' && area >= AVW * AVH * 0.4) return 'background';

  // small svg / img, or an absolutely-positioned graphic that isn't in flow →
  // icon or decoration. Distinguish by whether it's a stroked line drawing.
  const small = Math.max(w, h) <= 72;
  const cs = getComputedStyle(el);
  const floating = cs.position === 'absolute' || cs.position === 'fixed';
  if (kind === 'svg') {
    const svg = el.tagName.toLowerCase() === 'svg' ? el : el.querySelector('svg');
    if (svg) {
      const strokes = svg.querySelectorAll('[stroke]:not([stroke="none"]), path[d]').length;
      const fills = svg.querySelectorAll('[fill]:not([fill="none"])').length;
      // hand-drawn arrows/scribbles: mostly stroke, little fill, and floating
      if (strokes > 0 && fills <= strokes && (floating || Math.max(w, h) < 160)) return 'decoration';
    }
    if (small) return 'icon';
  }
  if (small) return floating ? 'decoration' : 'icon';
  if (floating && area < AVW * AVH * 0.15) return 'decoration';

  if (el.closest && el.closest('[class*="card" i], article, li, [class*="tile" i], figure')) return 'content';
  return 'content';
}

// ---------- 1. <img> (pick the largest srcset candidate) ----------
for (const img of document.querySelectorAll('img')) {
  const r = img.getBoundingClientRect();
  if (r.width < 4 || r.height < 4) continue;
  let url = img.currentSrc || img.src;
  if (!url) continue;
  push({ kind: 'img', url, role: roleOf(img, r.width, r.height, 'img', url),
         w: Math.round(r.width), h: Math.round(r.height),
         classes: ((img.className || '') + '').slice(0, 60), context: contextOf(img) });
}

// ---------- 2. inline <svg> (serialize markup) ----------
const ser = new XMLSerializer();
for (const svg of document.querySelectorAll('svg')) {
  if (svg.closest('svg') !== svg) continue; // skip nested
  const r = svg.getBoundingClientRect();
  if (r.width < 4 || r.height < 4) continue;
  let markup;
  try { markup = ser.serializeToString(svg); } catch (e) { continue; }
  if (!markup || markup.length > 60000) continue; // skip monster sprite sheets
  push({ kind: 'svg', svg: markup, url: null, role: roleOf(svg, r.width, r.height, 'svg'),
         w: Math.round(r.width), h: Math.round(r.height),
         classes: ((svg.getAttribute('class') || '')).slice(0, 60), context: contextOf(svg) });
}

// ---------- 3. background-image (incl. ::before / ::after) ----------
const urlsIn = (v) => {
  const res = [];
  if (!v || v === 'none') return res;
  for (const m of v.matchAll(/url\(\s*(['"]?)([^'")]+)\1\s*\)/g)) res.push(m[2]);
  return res;
};
for (const el of document.querySelectorAll('body *')) {
  const r = el.getBoundingClientRect();
  if (r.width < 8 || r.height < 8) continue;
  for (const pseudo of ['', '::before', '::after']) {
    const cs = getComputedStyle(el, pseudo || null);
    for (const raw of [cs.backgroundImage, cs.maskImage, cs.webkitMaskImage]) {
      for (const u of urlsIn(raw)) {
        if (u.startsWith('data:image/svg') && u.length < 400) continue; // tiny inline masks, skip
        push({ kind: 'bg', url: u, role: roleOf(el, r.width, r.height, 'bg', u),
               w: Math.round(r.width), h: Math.round(r.height),
               classes: ((el.className || '') + '').slice(0, 60), context: contextOf(el),
               pseudo: pseudo || undefined });
      }
    }
  }
}

// ---------- 4. <video> posters + <source> ----------
for (const v of document.querySelectorAll('video')) {
  const r = v.getBoundingClientRect();
  const poster = v.getAttribute('poster');
  if (poster) push({ kind: 'poster', url: poster, role: 'content',
                     w: Math.round(r.width), h: Math.round(r.height),
                     classes: '', context: contextOf(v) });
}

// Resolve relative → absolute
for (const a of out) {
  if (a.url && !/^(data:|https?:|blob:)/.test(a.url)) {
    try { a.url = new URL(a.url, location.href).href; } catch (e) {}
  }
}

return { pageUrl: location.href, viewport: { w: AVW, h: AVH }, assets: out };
