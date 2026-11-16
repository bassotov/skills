/* Contacts cleanup — cockpit UI.
   Vanilla JS, no build step, no external requests. Contract: reference/contracts.md */
(() => {
'use strict';

/* ---------------------------------------------------------------- utils */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const enc = encodeURIComponent;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const fmt = (n) => (typeof n === 'number' ? n.toLocaleString('en-US') : esc(n));
const plural = (n, one, many) => `${fmt(n)} ${n === 1 ? one : (many || one + 's')}`;
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const isTouch = () => matchMedia('(hover: none)').matches;
const hash = (s) => { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) | 0; return Math.abs(h); };
const safeSrc = (s) => (typeof s === 'string' && (/^\/(?!\/)/.test(s) || /^data:image\//.test(s)) ? s : '');
const safeHref = (s) => (typeof s === 'string' && /^(https?:|tg:|mailto:|tel:|sms:)/i.test(s) ? s : '');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/* ---------------------------------------------------------------- icons */
const ICONS = {
  phone: '<path d="M6.5 3.5h2.8l1.6 4.4-2 1.3a11.5 11.5 0 0 0 5.9 5.9l1.3-2 4.4 1.6v2.8a2 2 0 0 1-2.2 2A16.5 16.5 0 0 1 4.5 5.7a2 2 0 0 1 2-2.2z"/>',
  email: '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m3.5 7 8.5 6 8.5-6"/>',
  telegram: '<path d="M21 4.2 3 11.3l6 2.1 2.2 6.4 3.3-4 4.8 3.6z"/><path d="m9 13.4 7.6-5.6"/>',
  whatsapp: '<path d="M4.2 19.8 5.4 16A8.2 8.2 0 1 1 8.3 18.7z"/><path d="M9.2 9c.2 2.6 2.5 5 5.4 5.6l1.1-1.4-1.8-1-1 .8c-.9-.4-1.8-1.3-2.2-2.2l.8-1-1-1.8z"/>',
  note: '<path d="M6.5 3h8l4 4v12.5a1.5 1.5 0 0 1-1.5 1.5h-10A1.5 1.5 0 0 1 5.5 19.5v-15A1.5 1.5 0 0 1 6.5 3z"/><path d="M14 3v4.5h4.5M9 12.5h6.5M9 16.5h4.5"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  org: '<path d="M4.5 20.5v-15A1.5 1.5 0 0 1 6 4h7.5A1.5 1.5 0 0 1 15 5.5v15M15 9.5h3.5a1.5 1.5 0 0 1 1.5 1.5v9.5M3 20.5h18"/><path d="M8 8h3.5M8 11.5h3.5M8 15h3.5"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l2.8-2.8a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-2.8 2.8a4 4 0 0 0 5.7 5.7l1-1"/>',
  birthday: '<path d="M4.5 20.5h15v-7a2 2 0 0 0-2-2h-11a2 2 0 0 0-2 2z"/><path d="M4.5 16c1.9 1.3 3.8 1.3 5 0 1.3 1.3 3.7 1.3 5 0 1.2 1.3 3.1 1.3 5 0M12 11.5V8.5"/><path d="M12 3.5c1 1 1.1 2.4 0 3-1.1-.6-1-2 0-3z"/>',
  location: '<path d="M12 21s6.5-5.8 6.5-11a6.5 6.5 0 0 0-13 0c0 5.2 6.5 11 6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  x: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
  question: '<circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.6a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .8-1 1.5v.4M12 16.8h.01"/>',
  undo: '<path d="M9 14.5 4.5 10 9 5.5"/><path d="M4.5 10h10a5 5 0 0 1 0 10H12"/>',
  left: '<path d="M14.5 18 8.5 12l6-6"/>',
  right: '<path d="m9.5 18 6-6-6-6"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  back: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
  up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  down: '<path d="M12 5v14M6 13l6 6 6-6"/>',
  spark: '<path d="M12 3.5v4.2M12 16.3v4.2M3.5 12h4.2M16.3 12h4.2M6 6l2.9 2.9M15.1 15.1 18 18M6 18l2.9-2.9M15.1 8.9 18 6"/>',
  alert: '<path d="M10.3 4.3 2.9 17.5A2 2 0 0 0 4.6 20.5h14.8a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0z"/><path d="M12 9.5v4M12 17h.01"/>',
  layers: '<path d="m12 3.5 8.5 4.5-8.5 4.5L3.5 8z"/><path d="m3.5 12.5 8.5 4.5 8.5-4.5"/>',
  deck: '<rect x="6.5" y="3.5" width="11" height="15" rx="2"/><path d="M4 7v11.5A2.5 2.5 0 0 0 6.5 21H15"/>',
  review: '<path d="M8 6.5h11M8 12h11M8 17.5h11"/><path d="m3.5 6.5 1 1 2-2M3.5 12l1 1 2-2M3.5 17.5l1 1 2-2"/>',
  gallery: '<circle cx="8" cy="8" r="3.5"/><circle cx="16.5" cy="8" r="3.5"/><circle cx="8" cy="16.5" r="3.5"/><circle cx="16.5" cy="16.5" r="3.5"/>',
  plug: '<path d="M9 3.5v4M15 3.5v4M6.5 7.5h11v3a5.5 5.5 0 0 1-11 0zM12 16v4.5"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
  send: '<path d="M20.5 3.5 10 14M20.5 3.5 14 20.5l-4-6.5-6.5-4z"/>',
  trash: '<path d="M4.5 7h15M10 11v6M14 11v6M6.5 7l.9 12.1A1.5 1.5 0 0 0 8.9 20.5h6.2a1.5 1.5 0 0 0 1.5-1.4L17.5 7M9.5 7V4.5h5V7"/>',
  sparkles: '<path d="M12 4c.6 3.6 2.4 5.4 6 6-3.6.6-5.4 2.4-6 6-.6-3.6-2.4-5.4-6-6 3.6-.6 5.4-2.4 6-6z"/><path d="M18.5 15.5c.3 1.5 1 2.2 2.5 2.5-1.5.3-2.2 1-2.5 2.5-.3-1.5-1-2.2-2.5-2.5 1.5-.3 2.2-1 2.5-2.5z"/>',
  pencil: '<path d="M4 20l1-4.6L16.4 4a2.2 2.2 0 0 1 3.1 3.1L8.1 18.5z"/><path d="m14.4 6 3.1 3.1"/>',
  dot: '<circle cx="12" cy="12" r="2.5"/>',
};
const icon = (name, cls = '') => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ICONS.dot}</svg>`;
const TONE = { positive: 'pos', negative: 'neg', neutral: 'warn' };
const toneOf = (a) => (a && TONE[a.tone]) || 'none';
const TONE_ICON = { pos: 'check', neg: 'x', warn: 'question', none: 'dot' };
const KIND_ICON = { deck: 'deck', review: 'review', gallery: 'gallery' };
const pad2 = (n) => String(n).padStart(2, '0');
const postmark = () => `<svg class="postmark" viewBox="0 0 132 132" aria-hidden="true"><circle cx="66" cy="66" r="62" stroke-width="3"/><circle cx="66" cy="66" r="50" stroke-width="1.5"/><path stroke-width="2" d="M20 53h92M20 80h92"/><text x="66" y="43" text-anchor="middle">CLAUDE</text><text x="66" y="73.5" text-anchor="middle" class="pm-big">SENT</text><text x="66" y="99" text-anchor="middle">${esc(new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }).toUpperCase())}</text></svg>`;
const KIND_CTA = { deck: 'Start sorting', review: 'Review the changes', gallery: 'Check the photos' };

/* ---------------------------------------------------------------- api */
class NotFound extends Error {}
class Offline extends Error {}
const api = {
  async get(path) {
    let r;
    try { r = await fetch(path, { cache: 'no-store' }); } catch (e) { throw new Offline('offline'); }
    if (r.status === 404) throw new NotFound(path);
    if (!r.ok) throw new Offline('http ' + r.status);
    return r.json();
  },
  async send(method, path, body, opts = {}) {
    let r;
    try {
      r = await fetch(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), ...opts });
    } catch (e) { throw new Offline('offline'); }
    if (!r.ok) throw new Offline('http ' + r.status);
    return r.json();
  },
};

/* ---------------------------------------------------------------- chrome */
const main = $('#main');
const saveEl = $('#save');
let saveFadeT;
function setSave(status) {
  clearTimeout(saveFadeT);
  saveEl.className = 'save ' + (status || '');
  if (!status) { saveEl.innerHTML = ''; return; }
  const txt = { saving: 'Saving…', saved: 'Saved', offline: 'Offline — retrying' }[status];
  saveEl.innerHTML = `<span class="dot" aria-hidden="true"></span>${txt}`;
  if (status === 'saved') saveFadeT = setTimeout(() => saveEl.classList.add('fade'), 2200);
}
function setCrumb(html) { $('#crumb').innerHTML = html || ''; }
function setCtx(text) { $('#ctx').textContent = text || ''; }
function announce(t) { const a = $('#announce'); a.textContent = ''; setTimeout(() => { a.textContent = t; }, 30); }
addEventListener('scroll', () => $('#topbar').classList.toggle('scrolled', scrollY > 4), { passive: true });

function toast(text, actionLabel, onAction, ms = 4200) {
  const wrap = $('#toasts');
  const t = document.createElement('div');
  t.className = 'toast';
  t.innerHTML = `<span>${esc(text)}</span>${actionLabel ? `<button type="button">${esc(actionLabel)}</button>` : ''}`;
  wrap.innerHTML = ''; wrap.appendChild(t);
  const kill = () => { t.classList.add('out'); setTimeout(() => t.remove(), 220); };
  if (actionLabel) t.querySelector('button').onclick = () => { kill(); onAction(); };
  setTimeout(kill, ms);
  return kill;
}

function confirmModal({ title, body, ok, okClass = 'primary', cancel = 'Cancel' }) {
  return new Promise((resolve) => {
    const prevFocus = document.activeElement;
    const back = document.createElement('div');
    back.className = 'modal-back';
    back.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="mt">
      <h2 id="mt">${esc(title)}</h2><p>${body}</p>
      <div class="mrow"><button class="btn ghost" data-r="0">${esc(cancel)}</button><button class="btn ${okClass}" data-r="1">${ok}</button></div></div>`;
    document.body.appendChild(back);
    const done = (v) => { back.remove(); document.removeEventListener('keydown', onKey, true); prevFocus && prevFocus.focus && prevFocus.focus(); resolve(v); };
    const onKey = (e) => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(false); }
      else if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); done(true); }
      else if (e.key === 'Tab') { const b = $$('button', back); const i = b.indexOf(document.activeElement); e.preventDefault(); b[(i + (e.shiftKey ? -1 : 1) + b.length) % b.length].focus(); }
      else e.stopPropagation();
    };
    document.addEventListener('keydown', onKey, true);
    back.addEventListener('click', (e) => { if (e.target === back) done(false); const r = e.target.closest('[data-r]'); if (r) done(r.dataset.r === '1'); });
    $('[data-r="1"]', back).focus();
  });
}

/* count-up for numbers. Elements: <span data-count="key" data-to="123"> */
const lastNums = new Map();
function countUp(root = main) {
  $$('[data-count]', root).forEach((el) => {
    const key = el.dataset.count, to = Number(el.dataset.to);
    if (!isFinite(to)) return;
    const from = lastNums.has(key) ? lastNums.get(key) : Number(el.dataset.from ?? to);
    lastNums.set(key, to);
    if (from === to || reduced()) { el.textContent = fmt(to); return; }
    const t0 = performance.now(), dur = Math.min(1200, 500 + Math.abs(to - from) * 2);
    const tick = (t) => {
      if (!el.isConnected) return;
      const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      el.textContent = fmt(Math.round(from + (to - from) * e));
      if (p < 1) requestAnimationFrame(tick);
    };
    el.textContent = fmt(from);
    requestAnimationFrame(tick);
  });
}

/* ---------------------------------------------------------------- autosave */
function makeSaver(name, getData) {
  const url = '/api/decisions/' + enc(name);
  const lsKey = 'cc-pending:' + name;
  let timer = null, dirty = false, fails = 0, chain = Promise.resolve(true), alive = true;
  const stash = () => { try { localStorage.setItem(lsKey, JSON.stringify({ at: Date.now(), data: getData() })); } catch (e) { /* storage full / private mode */ } };
  function schedule(delay = 450) {
    dirty = true; stash(); setSave('saving');
    clearTimeout(timer); timer = setTimeout(flush, delay);
  }
  function flush() {
    clearTimeout(timer); timer = null;
    chain = chain.then(async () => {
      if (!dirty) return true;
      dirty = false;
      const body = getData();
      try {
        await api.send('PUT', url, body);
        fails = 0;
        if (!dirty) { try { localStorage.removeItem(lsKey); } catch (e) {} if (alive) setSave('saved'); }
        return true;
      } catch (e) {
        dirty = true; fails++;
        if (alive) setSave('offline');
        const d = Math.min(10000, 700 * 2 ** Math.min(fails, 4));
        clearTimeout(timer); timer = setTimeout(flush, d);
        return false;
      }
    });
    return chain;
  }
  function beacon() {
    if (!dirty) return;
    try { fetch(url, { method: 'PUT', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(getData()) }); } catch (e) {}
  }
  function stop() { alive = false; if (dirty) flush(); }
  return { schedule, flush, beacon, stop, get dirty() { return dirty; } };
}
/* Prefer an unsaved local copy (server was down when the user decided) over the server copy. */
function pendingLocal(name, server) {
  try {
    const raw = localStorage.getItem('cc-pending:' + name);
    if (!raw) return null;
    const p = JSON.parse(raw);
    const sAt = server && server.updated ? Date.parse(server.updated) : 0;
    if (p && p.data && (!sAt || p.at > sAt - 1000)) return p.data;
    localStorage.removeItem('cc-pending:' + name);
  } catch (e) {}
  return null;
}

/* ---------------------------------------------------------------- shared state */
let STATE = null; // last /api/state
async function loadState() { try { STATE = await api.get('/api/state'); } catch (e) { /* keep last */ } return STATE; }
function phaseFor(name) {
  if (!STATE || !STATE.phases) return null;
  const i = STATE.phases.findIndex((p) => p.task && p.task.name === name);
  return i < 0 ? null : { i, n: STATE.phases.length, phase: STATE.phases[i] };
}
function taskCrumb(kind, name, title) {
  const pf = phaseFor(name);
  const label = (pf && pf.phase.title) || title || name;
  setCrumb(`<span class="sep">/</span><b>${esc(label)}</b>`);
  setCtx(pf ? `Step ${pf.i + 1} of ${pf.n}` : '');
  document.title = `${label} · Contacts cleanup`;
  renderStrip(name);
}
/* "#/review/polish?edit" (the journey's "Change my answers" link) reopens a sent task; drop the flag
   from the address so a reload doesn't reopen it again. */
function consumeEdit(r) {
  if (!r.edit) return false;
  try { history.replaceState(null, '', `#/${r.kind}/${enc(r.name)}`); } catch (e) {}
  return true;
}

/* The journey strip: where this task sits in the 8 steps, and what comes after it. Context, not a CTA. */
function renderStrip(name) {
  const el = $('#jstrip'); if (!el) return;
  const ph = (STATE && STATE.phases) || [];
  if (name == null || !ph.length) { el.hidden = true; el.innerHTML = ''; document.body.classList.remove('has-strip'); return; }
  const pf = phaseFor(name);
  let cur = pf ? pf.i : ph.findIndex((p) => p.status === 'waiting_user' || p.status === 'active');
  if (cur < 0) cur = Math.min(ph.filter((p) => p.status === 'done' || p.status === 'skipped').length, ph.length - 1);
  const next = ph.slice(cur + 1).find((p) => p.status !== 'done' && p.status !== 'skipped');
  const nextTxt = next ? `Next: ${next.title || next.key}${next.eta_min ? ` · ~${Math.round(next.eta_min)} min` : ''}` : 'Last step';
  const title = (p) => esc(p.title || p.key);
  const wasOpen = !!$('.js-more[aria-expanded="true"]', el);
  el.innerHTML = `<div class="js-in">
    <a class="js-link" href="#/" aria-label="Step ${cur + 1} of ${ph.length}: ${title(ph[cur])}. ${esc(nextTxt)}. Back to the journey">
      <ol class="js-tabs" aria-hidden="true">${ph.map((p, i) => `<li class="${esc(p.status || 'todo')}${i === cur ? ' cur' : ''}"><span class="jn">${pad2(i + 1)}</span><span class="jt">${title(p)}</span></li>`).join('')}</ol>
      <span class="js-next">${esc(nextTxt)}</span>
    </a>
    <button type="button" class="js-more" aria-expanded="${wasOpen}" aria-controls="js-list" aria-label="Show all steps">${icon('down', 'i-sm')}</button>
    <ol class="js-list" id="js-list" ${wasOpen ? '' : 'hidden'}>${ph.map((p, i) => `<li class="${esc(p.status || 'todo')}${i === cur ? ' cur' : ''}"><span class="jn">${pad2(i + 1)}</span><span class="jt">${title(p)}</span><span class="js-st">${i === cur ? 'You are here' : p.status === 'done' ? 'Done' : p.status === 'skipped' ? 'Skipped' : ''}</span></li>`).join('')}
      <li class="js-go"><a href="#/">Open the journey ${icon('arrow', 'i-sm')}</a></li></ol>
  </div>`;
  el.hidden = false; document.body.classList.add('has-strip');
}
document.addEventListener('click', (e) => {
  const strip = $('#jstrip'); if (!strip) return;
  const more = e.target.closest && e.target.closest('.js-more');
  const list = $('#js-list'); if (!list) return;
  if (more) { const open = more.getAttribute('aria-expanded') !== 'true'; more.setAttribute('aria-expanded', String(open)); list.hidden = !open; return; }
  if (!list.hidden && !list.contains(e.target)) { list.hidden = true; const m = $('.js-more', strip); m && m.setAttribute('aria-expanded', 'false'); }
});

/* After a successful Submit: hold the "Sent" postmark for a moment, then go back to the journey by
   itself. Any touch, click, key or scroll means the user wants to stay — the return is cancelled. */
const AUTO_BACK_MS = 3000;
function autoReturn(host) {
  if (!host) return () => {};
  const note = document.createElement('p');
  note.className = 'autoback';
  note.innerHTML = `<span>Taking you back to the journey…</span><span class="ab-bar" aria-hidden="true"><i style="animation-duration:${AUTO_BACK_MS}ms"></i></span>`;
  host.appendChild(note);
  announce('Sent. Taking you back to the journey.');
  let live = true;
  const EV = ['pointerdown', 'keydown', 'wheel', 'touchstart'];
  const stop = () => {
    if (!live) return; live = false;
    clearTimeout(timer); EV.forEach((ev) => removeEventListener(ev, stop, true));
    note.remove();
  };
  const timer = setTimeout(() => { if (!live) return; stop(); location.hash = '#/'; }, AUTO_BACK_MS);
  EV.forEach((ev) => addEventListener(ev, stop, { capture: true, passive: true }));
  return stop;
}

/* Progress → time left, from how fast `busy.done` has been moving. Kept across page changes. */
const BUSY = { key: null, samples: [], endAt: null };
function busyTrack(busy) {
  if (!busy || typeof busy.total !== 'number' || busy.total <= 0) { BUSY.key = null; BUSY.samples = []; BUSY.endAt = null; return; }
  const key = `${busy.text}|${busy.total}`, done = Number(busy.done) || 0, t = Date.now();
  let last = BUSY.samples[BUSY.samples.length - 1];
  if (BUSY.key !== key || (last && done < last.done)) { BUSY.key = key; BUSY.samples = []; BUSY.endAt = null; last = null; }
  if (!last || last.done !== done) { BUSY.samples.push({ t, done }); if (BUSY.samples.length > 10) BUSY.samples.shift(); }
  const a = BUSY.samples[0], b = BUSY.samples[BUSY.samples.length - 1];
  if (BUSY.samples.length < 2 || b.t - a.t < 1500 || b.done <= a.done) return;
  BUSY.endAt = done >= busy.total ? b.t : b.t + (busy.total - b.done) / ((b.done - a.done) / (b.t - a.t));
}
function busyLeftText(busy) {
  if (!busy || BUSY.endAt == null) return '';
  if ((Number(busy.done) || 0) >= busy.total) return 'Finishing up';
  const ms = BUSY.endAt - Date.now();
  if (ms < 5000) return 'Any moment now';
  if (ms < 50000) return 'Under a minute left';
  const min = Math.ceil(ms / 60000);
  return min < 90 ? `About ${min} min left` : `About ${Math.round(min / 6) / 10} h left`;
}

/* ---------------------------------------------------------------- router */
let view = { cleanup() {} };
let routeSeq = 0;
function parseRoute() {
  const h = location.hash.replace(/^#\/?/, '');
  if (!h) return { kind: 'journey' };
  const [path, query] = h.split('?');
  const [kind, ...rest] = path.split('/');
  let name = rest.join('/');
  try { name = decodeURIComponent(name); } catch (e) { /* stray % in the address */ }
  if (['deck', 'review', 'gallery'].includes(kind) && name) return { kind, name, edit: query === 'edit' };
  return { kind: 'notfound' };
}
function route() {
  try { view.cleanup(); } catch (e) { console.error(e); }
  view = { cleanup() {} };
  const seq = ++routeSeq;
  const r = parseRoute();
  setCrumb(''); setCtx(''); setSave(''); renderStrip(null);
  document.title = 'Contacts cleanup';
  scrollTo(0, 0);
  const isLive = () => seq === routeSeq;
  const fn = { journey: viewJourney, deck: viewDeck, review: viewReview, gallery: viewGallery, notfound: viewNotFound }[r.kind];
  Promise.resolve(fn(r, isLive)).catch((e) => { if (isLive()) renderError(e, r); });
}
addEventListener('hashchange', route);
addEventListener('pagehide', () => { if (view.beacon) view.beacon(); });

function skeleton() { main.innerHTML = '<div class="skel" aria-busy="true" aria-label="Loading"><i class="h"></i><i style="width:60%"></i><i class="b"></i></div>'; }

function renderError(e, r) {
  if (!(e instanceof NotFound)) console.error(e);
  if (e instanceof NotFound) return viewNotFound(r);
  return viewOffline(r);
}
function viewNotFound(r) {
  const what = r && r.name ? `“${esc(r.name)}”` : 'this page';
  main.innerHTML = `<section class="state">
    <div class="art">${icon('search')}</div>
    <h1>Nothing here yet</h1>
    <p>We couldn't find ${what}. Claude may still be preparing it, or the link is old.</p>
    <div class="row"><a class="btn primary" href="#/">${icon('back')} Back to the journey</a></div>
  </section>`;
}
function viewOffline(r) {
  let stop = false;
  main.innerHTML = `<section class="state">
    <div class="art">${icon('plug')}</div>
    <h1>Can't reach the cockpit</h1>
    <p>The small helper on your computer that saves your answers isn't answering. Your decisions so far are safe.</p>
    <p style="margin-top:10px">Ask Claude to <b>“restart the cockpit”</b>, or run <code>cockpit.sh start</code>.</p>
    <div class="row"><button class="btn primary" id="retry">Try again</button></div>
    <span class="retry" aria-live="polite"><span class="dot" style="background:var(--faint);animation:pulse 1s infinite"></span>Checking every few seconds…</span>
  </section>`;
  $('#retry').onclick = () => route();
  (async () => {
    while (!stop) {
      await sleep(3000);
      if (stop) return;
      try { await api.get('/api/health'); if (!stop) route(); return; } catch (e) {}
    }
  })();
  view.cleanup = () => { stop = true; };
}

/* ================================================================ JOURNEY */
function relTime(t) {
  const d = Date.parse(t); if (!d) return '';
  const s = (Date.now() - d) / 1000;
  if (s < 45) return 'just now';
  if (s < 3600) return Math.round(s / 60) + ' min ago';
  if (s < 86400) return Math.round(s / 3600) + ' h ago';
  const dt = new Date(d);
  return dt.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
}
function etaText(min) {
  if (min == null || !isFinite(min)) return '';
  if (min < 1) return 'under a minute';
  if (min < 60) return `about ${Math.round(min)} min`;
  return `about ${Math.round(min / 6) / 10} h`;
}
function taskHref(task) { return task && task.type && task.name ? `#/${task.type}/${enc(task.name)}` : ''; }
const TASK_TITLES = {};
const STATUS_TAG = { active: 'Claude is on it', waiting_user: 'Needs you', skipped: 'Skipped' };

async function viewJourney(r, isLive) {
  let first = true, timer = null, prevPhases = {}, prevLogLen = null, lastJSON = '', failed = 0, changedAt = Date.now();
  const STALE_MS = 120000;
  document.title = 'Contacts cleanup';
  if (!STATE) skeleton();
  const tick = async () => {
    try {
      const st = await api.get('/api/state');
      failed = 0;
      STATE = st;
      if (!isLive()) return;
      const j = JSON.stringify(st);
      if (j !== lastJSON) { lastJSON = j; changedAt = Date.now(); busyTrack(st.busy); render(st); }
      else { $$('time[data-t]', main).forEach((el) => { el.textContent = relTime(el.dataset.t); }); }
      const isStale = Date.now() - changedAt >= STALE_MS;
      const stale = $('#stale'); if (stale) stale.hidden = !isStale;
      // the estimate counts down between updates; once nothing has moved for a while it means nothing
      const left = $('#busy-left'); if (left) left.textContent = isStale ? '' : busyLeftText(st.busy);
      const b = $('#j-banner'); if (b) b.remove();
    } catch (e) {
      failed++;
      if (!isLive()) return;
      if (first && !lastJSON) { viewOffline(r); return; }
      if (!$('#j-banner') && $('.page')) $('.page').insertAdjacentHTML('afterbegin', `<div class="banner" id="j-banner">${icon('plug')} Lost touch with the cockpit — reconnecting…</div>`);
    }
    first = false;
    if (isLive()) timer = setTimeout(tick, failed ? 3000 : 2000);
  };

  function render(st) {
    const phases = st.phases || [];
    const counts = st.counts || {};
    const now = st.now || {};
    const metrics = st.metrics || [];
    const log = (st.log || []).slice(-8).reverse();
    const tasks = st._tasks || {};
    const allDone = phases.length > 0 && phases.every((p) => p.status === 'done' || p.status === 'skipped');
    const doneN = phases.filter((p) => p.status === 'done' || p.status === 'skipped').length;
    const curIdx = phases.findIndex((p) => p.status === 'waiting_user' || p.status === 'active');
    const stepLbl = allDone ? 'All steps done' : phases.length ? `Step ${curIdx >= 0 ? curIdx + 1 : Math.min(doneN + 1, phases.length)} of ${phases.length}` : '';
    setCtx(stepLbl);
    $('#brand-name').textContent = st.title || 'Contacts cleanup';

    /* hero */
    const hasStart = typeof counts.start === 'number', hasNow = typeof counts.now === 'number';
    let countHTML = '';
    if (hasStart && hasNow && counts.start !== counts.now) {
      const d = counts.now - counts.start;
      const pct = counts.start ? Math.round((Math.abs(d) / counts.start) * 100) : 0;
      countHTML = `<div class="j-count" aria-label="${counts.start} contacts at the start, ${counts.now} now">
        <div class="big num"><span class="from">${fmt(counts.start)}</span><span class="arrow">→</span><span data-count="now" data-from="${counts.start}" data-to="${counts.now}">${fmt(counts.now)}</span></div>
        <div class="label">contacts, before → now <span class="delta"><span data-count="delta" data-from="0" data-to="${Math.abs(d)}">${fmt(Math.abs(d))}</span> ${d < 0 ? 'fewer' : 'more'}${pct ? ` · ${pct}%` : ''}</span></div></div>`;
    } else if (hasNow || hasStart) {
      const v = hasNow ? counts.now : counts.start;
      countHTML = `<div class="j-count"><div class="big num"><span data-count="now" data-from="0" data-to="${v}">${fmt(v)}</span></div><div class="label">contacts in your address book</div></div>`;
    }
    const startedD = st.started && new Date(st.started + 'T12:00:00');
    const started = st.started ? `Started ${startedD && !isNaN(startedD) ? startedD.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }) : esc(st.started)}` : 'Your contacts, tidied';

    /* now card */
    let nowHTML;
    const busy = st.busy;
    // a task the user has just sent and Claude hasn't visibly started on: answers can still be changed
    const sentPhase = !busy ? phases.find((p) => p.status === 'active' && taskHref(p.task)) : null;
    if (allDone && now.who !== 'user') {
      nowHTML = `<section class="now done-all" aria-labelledby="now-t">
        <div class="now-h"><span class="who">${icon('check', 'i-sm')} All done</span><span class="now-step">${plural(phases.length, 'step')}</span></div>
        <h2 id="now-t">${esc(now.title && now.title !== 'Sent to Claude' ? now.title : 'Your contacts are clean')}</h2>
        <p>${esc(now.detail || 'Every step is finished. Your backup stays in the workspace if you ever need it.')}</p>
        <div class="row"><span class="rstamp pos done-stamp">All clean</span></div>
      </section>`;
    } else if (!phases.length && !busy && now.who !== 'user') {
      nowHTML = `<section class="now agent" aria-labelledby="now-t">
        <div class="now-h"><span class="who">Not started yet</span></div>
        <h2 id="now-t">${esc(now.title || 'Waiting for Claude')}</h2>
        <p>${esc(now.detail || 'Ask Claude to start the contacts cleanup.')}</p>
        <div class="row"><span class="eta">${icon('arrow', 'i-sm')} In your chat with Claude, say “clean up my contacts”. This page fills in by itself.</span></div>
      </section>`;
    } else if (now.who === 'user') {
      const kind = (now.open || '').match(/^#\/(deck|review|gallery)\//);
      const cta = (kind && KIND_CTA[kind[1]]) || 'Open';
      nowHTML = `<section class="now user" aria-labelledby="now-t">
        <div class="now-h"><span class="who"><span class="pulse"></span>Your turn</span><span class="now-step">${stepLbl}</span></div>
        <h2 id="now-t">${esc(now.title || 'Over to you')}</h2>
        ${now.detail ? `<p>${esc(now.detail)}</p>` : ''}
        <div class="row">
          ${now.open ? `<a class="btn primary lg" href="${esc(now.open)}" id="now-cta">${esc(cta)} ${icon('arrow')}</a>` : ''}
          ${now.eta_min ? `<span class="eta">${icon('clock', 'i-sm')} ${etaText(now.eta_min)}</span>` : ''}
        </div>
      </section>`;
    } else {
      let busyHTML = '';
      if (busy && busy.text) {
        const has = typeof busy.total === 'number' && busy.total > 0;
        const pct = has ? clamp((busy.done || 0) / busy.total, 0, 1) * 100 : 0;
        busyHTML = `<div class="busy" role="progressbar" aria-label="${esc(busy.text)}" ${has ? `aria-valuemin="0" aria-valuemax="${busy.total}" aria-valuenow="${busy.done || 0}"` : ''}>
          <div class="bt"><span>${esc(busy.text)}</span>${has ? `<span class="num"><b>${Math.round(pct)}%</b> · ${fmt(busy.done || 0)} / ${fmt(busy.total)}</span>` : ''}</div>
          <div class="bar ${has ? '' : 'indet'}"><i style="width:${pct}%"></i></div>
          ${has ? `<div class="bl" id="busy-left" aria-live="off">${Date.now() - changedAt < STALE_MS ? busyLeftText(busy) : ''}</div>` : ''}</div>`;
      }
      else busyHTML = '<div class="busy quiet" aria-hidden="true"><div class="bar indet"><i></i></div></div>';
      nowHTML = `<section class="now agent" aria-labelledby="now-t">
        <div class="now-h"><span class="who"><span class="pulse"></span>Claude is working</span><span class="now-step">${stepLbl}</span></div>
        <h2 id="now-t">${esc(now.title || 'Working…')}</h2>
        ${now.detail ? `<p>${esc(now.detail)}</p>` : ''}
        ${busyHTML}
        <div class="row"><span class="eta">Nothing to do right now — this page updates by itself.</span>
          ${sentPhase ? `<a class="linkish" id="now-change" href="${taskHref(sentPhase.task)}?edit">Change my answers</a>` : ''}</div>
        <p class="stale" id="stale" ${Date.now() - changedAt < STALE_MS ? 'hidden' : ''}>Nothing has moved for a couple of minutes. If Claude looks idle, type <b>“continue”</b> in your chat with Claude — your answers are saved.</p>
      </section>`;
    }

    /* steps */
    const stepsHTML = phases.map((p, i) => {
      const href = taskHref(p.task);
      const s = p.status || 'todo';
      const eta = p.eta_min && s !== 'done' && s !== 'skipped' ? `~${Math.round(p.eta_min)} min` : '';
      let go = '';
      if (href && s === 'waiting_user') go = `<a class="btn primary sm" href="${href}">Open ${icon('right', 'i-sm')}</a>`;
      else if (href && s === 'active' && !busy) go = `<a class="view" href="${href}?edit">Change my answers</a>`;
      else if (href && (s === 'done' || s === 'active')) go = `<a class="view" href="${href}">View</a>`;
      const stTxt = s === 'done' ? `${icon('check')} Done` : s === 'skipped' ? 'Skipped' : s === 'active' ? 'Claude is on it' : eta;
      return `<li class="step ${esc(s)}" data-k="${esc(p.key)}">
        <span class="node" aria-hidden="true">${pad2(i + 1)}</span>
        <div><div class="t"><span>${esc(p.title || p.key)}</span>${s === 'waiting_user' ? `<span class="tag">${STATUS_TAG[s]}</span>` : ''}<span class="sr-only">— ${esc(s.replace('_', ' '))}</span></div>
        ${p.summary ? `<div class="s">${esc(p.summary)}</div>` : ''}</div>
        <div class="go">${stTxt ? `<span class="st">${stTxt}</span>` : ''}${go}</div></li>`;
    }).join('');
    const tabs = phases.map((p, i) => `<li class="tab ${esc(p.status || 'todo')}"><span class="tn">${pad2(i + 1)}${p.status === 'done' ? icon('check') : ''}</span><span class="tt">${esc(p.title || p.key)}</span></li>`).join('');

    /* unattached tasks */
    const attached = new Set(phases.filter((p) => p.task).map((p) => `${p.task.type}/${p.task.name}`));
    const nowM = (now.open || '').match(/^#\/(deck|review|gallery)\/(.+)$/);
    if (nowM) attached.add(`${nowM[1]}/${decodeURIComponent(nowM[2])}`);
    const extra = [];
    for (const [kind, names] of Object.entries(tasks)) for (const n of names || []) if (!attached.has(`${kind}/${n}`)) extra.push({ kind, n });
    const extraHTML = extra.length ? `<section aria-labelledby="ex-t"><div class="section-h"><h2 id="ex-t">${now.who === 'user' && !allDone ? 'Also ready for you' : 'Other tasks'}</h2></div>
      <div class="tasks">${extra.map((t) => `<a class="task" href="#/${t.kind}/${enc(t.n)}"><span class="ic">${icon(KIND_ICON[t.kind])}</span>
        <span><div class="tt">${esc(TASK_TITLES[`${t.kind}/${t.n}`] || t.n)}</div><div class="ts">${{ deck: 'Sort cards', review: 'Review changes', gallery: 'Photo check' }[t.kind]}</div></span>${icon('right')}</a>`).join('')}</div></section>` : '';

    /* metrics */
    const metricsHTML = metrics.length ? `<section aria-labelledby="m-t"><div class="section-h"><h2 id="m-t">So far</h2></div><div class="metrics">
      ${metrics.map((m) => `<div class="metric"><span class="l">${esc(m.label)}</span><span class="ld"></span><span class="v">${typeof m.value === 'number' ? `<span data-count="m:${esc(m.key)}" data-from="0" data-to="${m.value}">${fmt(m.value)}</span>` : esc(m.value)}</span></div>`).join('')}
      </div></section>` : '';

    /* log */
    const newCount = prevLogLen == null ? 0 : Math.max(0, (st.log || []).length - prevLogLen);
    prevLogLen = (st.log || []).length;
    const logHTML = `<section aria-labelledby="l-t"><div class="section-h"><h2 id="l-t">Activity</h2></div>
      ${log.length ? `<ul class="log">${log.map((e, i) => `<li class="${i < newCount ? 'new' : ''}"><span>${esc(e.text)}</span><time data-t="${esc(e.t)}" datetime="${esc(e.t)}">${relTime(e.t)}</time></li>`).join('')}</ul>` : '<p class="empty-line">Nothing yet — updates appear here as Claude works.</p>'}</section>`;

    const focusId = document.activeElement && /^now-(cta|change)$/.test(document.activeElement.id) ? document.activeElement.id : '';
    main.innerHTML = `<div class="page">
      <div class="j-hero"><div><div class="eyebrow">${started}</div><h1>${esc(st.title || 'Contacts cleanup')}</h1></div>${countHTML}</div>
      <div class="j-grid">
        <div class="j-main"><div class="file">${phases.length ? `<ol class="tabs" aria-hidden="true">${tabs}</ol>` : ''}${nowHTML}</div>
          ${phases.length ? `<section aria-labelledby="s-t"><div class="section-h"><h2 id="s-t">The journey</h2><span class="muted">${doneN} of ${phases.length} done</span></div><ol class="steps">${stepsHTML}</ol></section>` : ''}
        </div>
        <div class="j-side">${extraHTML}${metricsHTML}${logHTML}</div>
      </div>
      <footer class="colophon">${phases.some((p) => p.key === 'backup' && p.status === 'done') ? 'A full backup was saved before anything else. ' : ''}Nothing changes in your contacts until you approve it.</footer></div>`;
    if (focusId && $('#' + focusId)) $('#' + focusId).focus();
    // phase transition flash
    phases.forEach((p) => {
      if (prevPhases[p.key] && prevPhases[p.key] !== p.status) { const el = $(`.step[data-k="${CSS.escape(p.key)}"]`); if (el) el.classList.add('flash'); }
      prevPhases[p.key] = p.status;
    });
    countUp();
  }

  view.cleanup = () => { clearTimeout(timer); };
  await tick();
  // friendly titles for tasks that aren't attached to a phase (fetched once, cached)
  const missing = [];
  for (const [kind, names] of Object.entries((STATE && STATE._tasks) || {})) for (const n of names || []) if (!(`${kind}/${n}` in TASK_TITLES)) missing.push([kind, n]);
  if (missing.length) {
    await Promise.all(missing.map(([kind, n]) => api.get(`/api/${kind}/${enc(n)}`).then((d) => { TASK_TITLES[`${kind}/${n}`] = (d && d.title) || n; }).catch(() => { TASK_TITLES[`${kind}/${n}`] = n; })));
    if (isLive() && STATE && $('.j-grid')) render(STATE);
  }
}

/* ================================================================ DECK */
const DEFAULT_ACTIONS = [
  { key: 'keep', label: 'Keep', hotkey: 'k', tone: 'positive', swipe: 'right' },
  { key: 'delete', label: 'Delete', hotkey: 'd', tone: 'negative', swipe: 'left' },
  { key: 'unsure', label: 'Not sure', hotkey: 'u', tone: 'neutral', swipe: 'up' },
];

function avatarHTML(c, cls = '') {
  const src = safeSrc(c.avatar || c.src);
  const h = hash(c.id || c.title) % 360;
  const ini = esc((c.initials || (c.title || '?').split(/\s+/).map((w) => w[0]).join('').slice(0, 2) || '?').toUpperCase());
  return `<div class="av ${cls}" style="--h:${h}"><span>${ini}</span>${src ? `<img src="${esc(src)}" alt="" loading="lazy" draggable="false">` : ''}</div>`;
}

const FIELD_LABEL = { phone: 'Tel', email: 'Email', telegram: 'Telegram', whatsapp: 'WhatsApp', note: 'Note', clock: 'Talked', org: 'Work', link: 'Link', birthday: 'Birthday', location: 'Place' };
const FIELD_MONO = { phone: 1, email: 1, telegram: 1, whatsapp: 1, link: 1 };

async function viewDeck(r, isLive) {
  const name = r.name;
  skeleton();
  const [deck, saved] = await Promise.all([api.get('/api/deck/' + enc(name)), api.get('/api/decisions/' + enc(name)).catch((e) => { if (e instanceof NotFound) return {}; throw e; }), loadState()]);
  if (!isLive()) return;
  taskCrumb('deck', name, deck.title);

  /* ---- model */
  const actions = (deck.actions && deck.actions.length ? deck.actions : DEFAULT_ACTIONS).map((a) => ({ ...a, t: toneOf(a) }));
  const actBy = Object.fromEntries(actions.map((a) => [a.key, a]));
  const bySwipe = {}; actions.forEach((a) => { if (a.swipe && !bySwipe[a.swipe]) bySwipe[a.swipe] = a; });
  const byHot = {}; actions.forEach((a) => { if (a.hotkey) byHot[String(a.hotkey).toLowerCase()] = a; });
  const cards = Array.isArray(deck.cards) ? deck.cards : [];
  let buckets = (deck.buckets || []).map((b) => ({ ...b }));
  const known = new Set(buckets.map((b) => b.key));
  const pileCards = {}; buckets.forEach((b) => { pileCards[b.key] = []; });
  for (const c of cards) {
    let k = c.bucket;
    if (!known.has(k)) {
      k = '_other';
      if (!known.has(k)) { known.add(k); pileCards[k] = []; buckets.push({ key: k, label: buckets.length ? 'Other' : 'All cards', hint: '', bulk: [] }); }
    }
    pileCards[k].push(c);
  }
  buckets = buckets.filter((b) => pileCards[b.key].length);
  const local = pendingLocal(name, saved);
  const src = local || saved || {};
  const D = Object.assign({}, src.decisions || {});
  for (const k of Object.keys(D)) if (!actBy[D[k]]) delete D[k];
  const C = {};
  buckets.forEach((b) => { const v = src.cursor && src.cursor[b.key]; C[b.key] = Number.isInteger(v) ? clamp(v, 0, pileCards[b.key].length) : 0; });
  const undecidedIn = (k) => pileCards[k].reduce((n, c) => n + (D[c.id] ? 0 : 1), 0);
  let pile = (src.pile && pileCards[src.pile]) ? src.pile : ((buckets.find((b) => undecidedIn(b.key) > 0) || buckets[0] || {}).key);
  let submitted = src.submitted || null;
  const reopened = consumeEdit(r) && !!submitted;
  if (reopened) submitted = null;
  let stopAuto = () => {};
  const getData = () => {
    const o = { kind: 'deck', decisions: D, cursor: C, pile };
    if (submitted) o.submitted = submitted;
    return o;
  };
  const saver = makeSaver(name, getData);
  if (local || reopened) saver.schedule(50);

  const totalUndecided = () => cards.reduce((n, c) => n + (D[c.id] ? 0 : 1), 0);
  let mode = submitted ? 'sent' : (cards.length && totalUndecided() === 0 ? 'finish' : 'cards');
  const undo = [];
  const times = [];
  let celebrate = false, enterAnim = '';

  if (!cards.length) {
    main.innerHTML = `<section class="state"><div class="art">${icon('deck')}</div><h1>No cards to sort</h1>
      <p>This deck is empty — there's nothing for you to do here.</p><div class="row"><a class="btn primary" href="#/">${icon('back')} Back to the journey</a></div></section>`;
    return;
  }

  /* ---- frame */
  const hotHint = (a) => (a.hotkey ? `<kbd>${esc(a.hotkey)}</kbd>` : '');
  const actBtn = (a, extra = '') => `<button type="button" class="btn act tone-${a.t} ${extra}" data-act="${esc(a.key)}" aria-keyshortcuts="${esc(a.hotkey || '')}">${icon(TONE_ICON[a.t])}<span>${esc(a.label)}</span>${hotHint(a)}</button>`;
  // order: left-swipe action first, right-swipe last (matches the gesture)
  const ordered = actions.slice().sort((a, b) => ({ left: 0, down: 1, up: 2, right: 3 }[a.swipe] ?? 1.5) - ({ left: 0, down: 1, up: 2, right: 3 }[b.swipe] ?? 1.5));
  main.innerHTML = `<div class="deck">
    <aside class="deck-left">
      <div class="deck-title"><h1>${esc(deck.title || 'Sort your contacts')}</h1>${deck.subtitle ? `<p>${esc(deck.subtitle)}</p>` : ''}</div>
      <div class="deck-mtop" id="mtop"></div>
      <div class="piles" role="tablist" aria-label="Piles" id="piles"></div>
    </aside>
    <section class="deck-center" aria-label="Cards">
      <div class="pilehead" id="pilehead"></div>
      <div class="stage" id="stage"><div class="stack" id="stack"></div><div class="fly" id="fly"></div></div>
      <div class="actions" id="actions">
        <button type="button" class="btn nav" data-nav="back" aria-label="Previous card" title="Previous card (←)">${icon('left')}</button>
        ${ordered.map((a) => actBtn(a)).join('')}
        <button type="button" class="btn nav" data-nav="skip" aria-label="Skip for now" title="Skip for now (→)">${icon('right')}</button>
      </div>
      <div class="subactions" id="subactions"><button type="button" class="btn ghost sm" data-nav="undo">${icon('undo', 'i-sm')} Undo <kbd>Z</kbd></button></div>
    </section>
    <aside class="deck-right" id="side"></aside>
  </div>
  <div class="mbar" id="mbar">
    <button type="button" class="btn nav" data-nav="back" aria-label="Previous card">${icon('left')}</button>
    ${ordered.map((a) => actBtn(a)).join('')}
    <button type="button" class="btn nav" data-nav="skip" aria-label="Skip for now">${icon('right')}</button>
  </div>`;
  const stackEl = $('#stack'), flyEl = $('#fly');

  /* ---- stats */
  function stats() {
    const per = {}; const tot = { decided: 0, total: cards.length, by: {} };
    actions.forEach((a) => { tot.by[a.key] = 0; });
    for (const b of buckets) {
      const s = { total: pileCards[b.key].length, decided: 0, by: {} };
      for (const c of pileCards[b.key]) { const d = D[c.id]; if (d) { s.decided++; s.by[d] = (s.by[d] || 0) + 1; tot.by[d]++; } }
      tot.decided += s.decided; per[b.key] = s;
    }
    return { per, tot };
  }
  function pace() {
    const gaps = [];
    for (let i = Math.max(1, times.length - 16); i < times.length; i++) gaps.push(Math.min(20000, times[i] - times[i - 1]));
    if (gaps.length < 2) return 4000;
    gaps.sort((a, b) => a - b);
    return gaps[Math.floor(gaps.length / 2)];
  }
  /* Piles the user can clear with one "Mark the rest" click (Claude suggests that same action for
     nearly every card) shouldn't count as minutes of swiping. */
  function quickLeft() {
    let n = 0;
    for (const b of buckets) {
      const bulk = (b.bulk || []).filter((k) => actBy[k]);
      if (!bulk.length) continue;
      const und = pileCards[b.key].filter((c) => !D[c.id]);
      if (und.length < 5) continue;
      if (und.filter((c) => bulk.includes(c.suggest)).length >= und.length * 0.6) n += und.length;
    }
    return n;
  }
  const leftText = (n) => {
    if (!n) return 'All sorted';
    const min = (Math.max(0, n - quickLeft()) * pace()) / 60000;
    return min < 1 ? 'Under a minute left' : `About ${Math.ceil(min)} min left`;
  };
  const stackbar = (by, total) => {
    if (!total) return '<div class="stackbar"></div>';
    return `<div class="stackbar" aria-hidden="true">${actions.map((a) => (by[a.key] ? `<i class="f-${a.t}" style="width:${(by[a.key] / total) * 100}%"></i>` : '')).join('')}</div>`;
  };

  /* ---- render parts */
  function renderPiles(S) {
    $('#piles').innerHTML = buckets.map((b, i) => {
      const s = S.per[b.key]; const done = s.decided === s.total;
      return `<button type="button" role="tab" class="pile ${done ? 'complete' : ''}" aria-selected="${b.key === pile && mode === 'cards'}" data-pile="${esc(b.key)}" title="${i < 9 ? `Press ${i + 1}` : ''}">
        <span class="pl">${done ? icon('check', 'i-sm') : ''}<span>${esc(b.label || b.key)}</span></span><span class="pc num">${s.decided}/${s.total}</span>
        <span class="pb">${actions.map((a) => (s.by[a.key] ? `<i class="f-${a.t}" style="width:${(s.by[a.key] / s.total) * 100}%"></i>` : '')).join('')}</span></button>`;
    }).join('');
    const sel = $('.pile[aria-selected="true"]');
    if (sel && sel.scrollIntoView && innerWidth <= 1100) {
      const p = $('#piles'); const l = sel.offsetLeft - p.clientWidth / 2 + sel.clientWidth / 2;
      p.scrollTo({ left: l, behavior: reduced() ? 'auto' : 'smooth' });
    }
  }
  function renderSide(S) {
    const t = S.tot, und = t.total - t.decided;
    const allDone = und === 0;
    $('#side').innerHTML = `<div class="prog">
        <div><div class="pn num">${fmt(t.decided)} <small>of ${fmt(t.total)} sorted</small></div></div>
        ${stackbar(t.by, t.total)}
        <div class="pt">${mode === 'sent' ? 'Sent to Claude' : leftText(und)}</div>
        ${mode === 'cards' && quickLeft() ? `<div class="pq">${fmt(quickLeft())} of them sit in piles you can clear with one click.</div>` : ''}
        <div class="totals">${actions.map((a) => `<div><span class="dot ${a.t}"></span>${esc(a.label)}<span class="num">${fmt(t.by[a.key])}</span></div>`).join('')}
          <div class="un"><span class="dot none"></span>Not decided yet<span class="num">${fmt(und)}</span></div></div>
        ${mode === 'cards' ? `<button type="button" class="btn ${allDone ? 'primary' : ''}" data-nav="finish">${allDone ? `Send to Claude ${icon('arrow')}` : 'Finish early…'}</button>` : ''}
      </div>
      <div class="keys" aria-label="Keyboard shortcuts"><div class="label" style="grid-column:1/-1">Keys</div>
        ${actions.filter((a) => a.hotkey).map((a) => `<kbd>${esc(a.hotkey)}</kbd><span>${esc(a.label)}${a.swipe ? ` · or swipe ${esc(a.swipe)}` : ''}</span>`).join('')}
        <kbd>←</kbd><span>Previous card</span><kbd>→</kbd><span>Skip for now</span><kbd>Z</kbd><span>Undo</span>
        ${buckets.length > 1 ? `<kbd>1–${Math.min(9, buckets.length)}</kbd><span>Switch pile</span>` : ''}
      </div>`;
    $('#mtop').innerHTML = `<div class="mt-row"><b>${fmt(t.decided)}/${fmt(t.total)}</b>${stackbar(t.by, t.total)}<span>${mode === 'sent' ? 'Sent' : und ? leftText(und).replace(' left', '') : 'Done'}</span>
      ${mode === 'cards' ? `<button type="button" class="btn ghost sm fin" data-nav="undo" aria-label="Undo">${icon('undo', 'i-sm')}</button><button type="button" class="btn ${allDone ? 'primary' : ''} sm fin" data-nav="finish">${allDone ? 'Send' : 'Finish'}</button>` : ''}</div>`;
  }
  function renderPileHead(S) {
    const b = buckets.find((x) => x.key === pile);
    const ph = $('#pilehead');
    if (mode !== 'cards' || !b) { ph.innerHTML = ''; return; }
    const und = S.per[pile].total - S.per[pile].decided;
    const bulk = (b.bulk || []).filter((k) => actBy[k]);
    ph.innerHTML = `<div><div class="ph-t">Pile ${buckets.indexOf(b) + 1} of ${buckets.length} · ${esc(b.label || b.key)}</div>${b.hint ? `<div class="ph-h">${esc(b.hint)}</div>` : ''}</div>
      ${bulk.length && und ? `<div class="bulk">${bulk.map((k) => `<button type="button" class="btn sm" data-bulk="${esc(k)}"><span class="dot ${actBy[k].t}"></span><span class="lbl-long">Mark the rest:</span><span class="lbl-short">Rest →</span> ${esc(actBy[k].label)} <span class="muted num">${und}</span></button>`).join('')}</div>` : ''}`;
  }
  function fieldHTML(f) {
    const href = safeHref(f.href);
    // the label already says "Talked", so drop the repeated lead-in and keep the part that decides
    const raw = f.icon === 'clock' ? String(f.text ?? '').replace(/^Last (talked|contact):\s*/i, '') : f.text;
    const txt = href ? `<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">${esc(raw)}</a>` : esc(raw);
    return `<li class="${FIELD_MONO[f.icon] ? '' : 'prose'}${f.icon === 'clock' ? ' when' : ''}" title="${esc(f.text)}"><span class="fl">${esc(FIELD_LABEL[f.icon] || 'Info')}</span><span class="ft">${txt}${f.sub ? `<span class="fs">${esc(f.sub)}</span>` : ''}</span></li>`;
  }
  function cardHTML(c, pos, idx, total) {
    if (pos > 0) return `<article class="c p${pos}" aria-hidden="true"></article>`;
    // "when did we last talk" decides most cards in two seconds: always the first line, never cut off
    const all = c.fields || [];
    const fields = all.filter((f) => f.icon === 'clock').concat(all.filter((f) => f.icon !== 'clock'));
    const MAX = innerWidth <= 720 ? 4 : 6;
    const shown = fields.slice(0, MAX);
    const dec = D[c.id] && actBy[D[c.id]];
    const sug = c.suggest && actBy[c.suggest];
    return `<article class="c p0 ${enterAnim}" data-id="${esc(c.id)}" aria-label="${esc(c.title)}">
      <div class="wash"><span class="rstamp"></span></div>
      <header class="c-top"><div><div class="c-title">${esc(c.title || 'No name')}</div>${c.subtitle ? `<div class="c-sub">${esc(c.subtitle)}</div>` : ''}</div>${avatarHTML(c)}</header>
      ${dec ? `<span class="stamp rstamp ${dec.t}">${esc(dec.label)}</span>` : ''}
      ${(c.flags || []).length ? `<div class="c-flags">${c.flags.map((f) => `<span class="chip ${f.tone === 'warn' ? 'warn' : ''}">${f.tone === 'warn' ? icon('alert', 'i-sm') : ''}${esc(f.text)}</span>`).join('')}</div>` : ''}
      ${shown.length ? `<ul class="c-fields">${shown.map(fieldHTML).join('')}${fields.length > MAX ? `<li class="more">+ ${fields.length - MAX} more</li>` : ''}</ul>` : '<div class="c-fields none">No phone, email or notes</div>'}
      <div class="c-foot"><span class="suggest">${sug ? `${icon('pencil', 'i-sm')}<span>Claude suggests <b>${esc(sug.label)}</b>${c.reason ? ` · ${esc(c.reason)}` : ''}</span>` : (c.reason ? `${icon('pencil', 'i-sm')}<span>${esc(c.reason)}</span>` : '')}</span><span class="c-pos">${idx + 1} / ${total}</span></div>
    </article>`;
  }
  function renderStage(S) {
    const list = pileCards[pile] || [];
    const n = list.length, cur = C[pile];
    let html = '';
    const actionsVisible = mode === 'cards' && cur < n;
    $('#actions').style.visibility = actionsVisible ? '' : 'hidden';
    $('#subactions').style.visibility = mode === 'cards' ? '' : 'hidden';
    $('#mbar').classList.toggle('hidden', !actionsVisible);
    if (mode === 'sent') {
      html = `<div class="panel celebrate" role="status">${postmark()}
        <h2>Sent — Claude is on it</h2><p>${esc(deck.sent_note || 'Your answers are with Claude.')} Progress shows up on the journey page.</p>
        <div class="cta"><a class="btn primary lg" href="#/">Back to the journey ${icon('arrow')}</a>
        <button type="button" class="linkish" data-nav="reopen">Change my answers</button></div></div>`;
    } else if (mode === 'finish') {
      const und = S.tot.total - S.tot.decided;
      html = `<div class="panel ${celebrate ? 'celebrate' : ''}">
        ${und ? `<div class="label">${fmt(S.tot.decided)} of ${fmt(S.tot.total)} sorted</div>` : '<div class="rstamp big pos">Sorted</div>'}
        <h2>${und ? 'Ready when you are' : 'Every card has an answer'}</h2>
        <p>${und ? 'Send what you have so far — Claude takes it from here.' : `You went through all ${fmt(S.tot.total)} cards. Nice work.`}</p>
        <div class="sumgrid">${actions.map((a) => `<div class="${a.t}"><div class="v num">${fmt(S.tot.by[a.key])}</div><div class="l"><span class="dot ${a.t}"></span>${esc(a.label)}</div></div>`).join('')}</div>
        ${und ? `<div class="note warn" style="margin-top:16px">${icon('alert', 'i-sm')} ${plural(und, 'undecided card')} will be left as ${und === 1 ? 'it is' : 'they are'}.</div>` : ''}
        ${deck.submit_note ? `<p class="fine">${esc(deck.submit_note)}</p>` : ''}
        <div class="cta"><button type="button" class="btn primary lg" data-nav="submit">${icon('send')} ${esc(deck.submit_label || 'Send to Claude')}</button>
        <button type="button" class="linkish" data-nav="back-to-cards">${und ? 'Keep sorting' : 'Look through the cards again'}</button></div></div>`;
    } else if (cur >= n) {
      const s = S.per[pile]; const und = s.total - s.decided;
      const next = buckets.find((b) => b.key !== pile && S.per[b.key].decided < S.per[b.key].total);
      const b = buckets.find((x) => x.key === pile);
      if (!und) {
        html = `<div class="panel ${celebrate ? 'celebrate' : ''}"><div class="rstamp big pos">Pile done</div>
          <h2>${esc(b.label)}</h2>
          <p>${actions.filter((a) => s.by[a.key]).map((a) => `${fmt(s.by[a.key])} ${esc(a.label.toLowerCase())}`).join(' · ')}</p>
          <p class="fine">Marked only — nothing has changed in your contacts.</p>
          <div class="cta">${next ? `<button type="button" class="btn primary lg" data-pile-go="${esc(next.key)}">Next: ${esc(next.label)} · ${fmt(S.per[next.key].total - S.per[next.key].decided)} ${icon('arrow')}</button>`
            : `<button type="button" class="btn primary lg" data-nav="finish">Review &amp; send ${icon('arrow')}</button>`}
          <button type="button" class="linkish" data-nav="restart">Look through this pile again</button></div></div>`;
      } else {
        html = `<div class="panel"><div class="label">${esc(b.label)}</div><h2>End of the pile</h2>
          <p>You skipped ${plural(und, 'card')} in “${esc(b.label)}”. Skipped cards stay as they are unless you decide.</p>
          <div class="cta"><button type="button" class="btn primary lg" data-nav="first-skipped">Go to the skipped ${und === 1 ? 'card' : 'cards'} ${icon('arrow')}</button>
          ${next ? `<button type="button" class="linkish" data-pile-go="${esc(next.key)}">Move on to ${esc(next.label)}</button>` : `<button type="button" class="linkish" data-nav="finish">Finish and send</button>`}</div></div>`;
      }
    } else {
      html = [2, 1].map((k) => (list[cur + k] ? cardHTML(list[cur + k], k) : '')).join('') + cardHTML(list[cur], 0, cur, n);
      announce(`${list[cur].title || 'No name'}, card ${cur + 1} of ${n} in ${(buckets.find((x) => x.key === pile) || {}).label || ''}`);
    }
    stackEl.innerHTML = html;
    // highlight the decided action on the buttons
    const dk = actionsVisible ? D[list[cur].id] : null;
    $$('[data-act]').forEach((b) => b.classList.toggle('chosen', b.dataset.act === dk));
    enterAnim = ''; celebrate = false;
    bindDrag();
  }
  function render() {
    const S = stats();
    renderPiles(S); renderSide(S); renderPileHead(S); renderStage(S);
  }

  /* ---- actions */
  function commitFlyer(el, dir, fromTransform, delay = 0) {
    if (!el) return;
    if (reduced()) { el.remove(); return; }
    el.classList.remove('promote', 'returning', 'dragging');
    el.querySelector('.wash') && (el.querySelector('.wash').style.opacity = el.querySelector('.wash').style.opacity || '0');
    flyEl.appendChild(el);
    el.style.transform = fromTransform || '';
    const W = Math.max(innerWidth, 900), H = Math.max(innerHeight, 800);
    const to = { left: `translate(${-W}px, 40px) rotate(-28deg)`, right: `translate(${W}px, 40px) rotate(28deg)`, up: `translate(0, ${-H}px) rotate(-4deg)`, down: `translate(0, ${H}px) rotate(4deg)` }[dir] || `translate(0, ${H}px)`;
    const go = () => requestAnimationFrame(() => {
      el.style.transition = 'transform .34s cubic-bezier(.3,.6,.4,1), opacity .34s';
      el.style.transform = to; el.style.opacity = '0.2';
    });
    if (delay) setTimeout(go, delay); else go();
    setTimeout(() => el.remove(), 380 + delay);
  }
  function washFor(el, a, dir, p) {
    const w = el && el.querySelector('.wash'); if (!w) return;
    if (!a) { w.style.opacity = '0'; return; }
    w.className = `wash ${dir} ${a.t}`;
    w.firstElementChild.textContent = a.label;
    w.style.opacity = String(clamp(p, 0, 1));
  }
  function decide(key, opts = {}) {
    if (mode !== 'cards') return;
    const list = pileCards[pile]; const cur = C[pile];
    if (cur >= list.length) return;
    const a = actBy[key]; if (!a) return;
    const c = list[cur];
    const before = stats().per[pile];
    undo.push({ type: 'one', pile, cursor: cur, changes: [[c.id, D[c.id]]] });
    if (undo.length > 500) undo.shift();
    D[c.id] = key;
    submitted = null;
    times.push(Date.now());
    // advance to next undecided after cur
    let nx = list.length;
    for (let i = cur + 1; i < list.length; i++) if (!D[list[i].id]) { nx = i; break; }
    C[pile] = nx;
    const el = stackEl.querySelector('.c.p0');
    const after = stats();
    if (after.tot.decided === after.tot.total) { mode = 'finish'; celebrate = true; C[pile] = list.length; }
    else if (nx >= list.length && after.per[pile].decided === after.per[pile].total && before.decided < before.total) celebrate = true;
    enterAnim = 'promote';
    const dir = a.swipe || (a.t === 'pos' ? 'right' : a.t === 'neg' ? 'left' : 'up');
    // key / button commit: the stamp lands first, then the card leaves
    const stampIt = el && !opts.fromTransform && !reduced();
    if (stampIt) { washFor(el, a, dir, 1); el.querySelector('.wash').classList.add('thud'); }
    commitFlyer(el, dir, opts.fromTransform, stampIt ? 110 : 0);
    pressFeedback(key);
    saver.schedule();
    render();
  }
  function pressFeedback(key) {
    $$(`[data-act="${CSS.escape(key)}"]`).forEach((b) => { b.classList.add('pressed'); setTimeout(() => b.classList.remove('pressed'), 120); });
  }
  function nudge() { const el = stackEl.querySelector('.c.p0, .panel'); if (el && !reduced()) { el.classList.remove('nudge'); void el.offsetWidth; el.classList.add('nudge'); } }
  function back() {
    if (mode === 'finish') { mode = 'cards'; C[pile] = Math.max(0, pileCards[pile].length - 1); enterAnim = 'returning'; render(); return; }
    if (mode !== 'cards') return;
    if (C[pile] > 0) { C[pile]--; enterAnim = 'returning'; saver.schedule(800); render(); return; }
    const i = buckets.findIndex((b) => b.key === pile);
    if (i > 0) { pile = buckets[i - 1].key; C[pile] = Math.max(0, pileCards[pile].length - 1); enterAnim = 'returning'; saver.schedule(800); render(); return; }
    nudge();
  }
  function skip() {
    if (mode !== 'cards') return;
    const n = pileCards[pile].length;
    if (C[pile] >= n) { nudge(); return; }
    C[pile] = C[pile] + 1;
    enterAnim = 'promote';
    commitFlyer(stackEl.querySelector('.c.p0'), 'down');
    saver.schedule(800);
    render();
  }
  function doUndo() {
    const u = undo.pop();
    if (!u) { toast('Nothing to undo'); return; }
    for (const [id, prev] of u.changes) { if (prev) D[id] = prev; else delete D[id]; }
    pile = u.pile; C[pile] = u.cursor; mode = 'cards'; submitted = null;
    times.pop();
    enterAnim = 'returning';
    saver.schedule();
    render();
    announce('Undone');
  }
  function switchPile(k) {
    if (!pileCards[k]) return;
    pile = k; mode = 'cards';
    enterAnim = 'promote';
    saver.schedule(800);
    render();
  }
  async function bulk(key) {
    const a = actBy[key]; const b = buckets.find((x) => x.key === pile);
    const ids = pileCards[pile].filter((c) => !D[c.id]).map((c) => c.id);
    if (!ids.length) return;
    const ok = await confirmModal({
      title: `Mark ${plural(ids.length, 'card')} as “${a.label}”?`,
      body: `Every card in “${esc(b.label)}” you haven't decided yet. Cards you already decided stay as they are. This only marks them — nothing changes in your contacts yet, and you can undo it.`,
      ok: `${esc(a.label)} ${fmt(ids.length)}`,
      okClass: a.t === 'neg' ? 'solid-neg' : a.t === 'pos' ? 'solid-pos' : a.t === 'warn' ? 'solid-warn' : 'primary',
    });
    if (!ok) return;
    undo.push({ type: 'bulk', pile, cursor: C[pile], changes: ids.map((id) => [id, undefined]) });
    ids.forEach((id) => { D[id] = key; });
    submitted = null;
    C[pile] = pileCards[pile].length;
    const S = stats();
    if (S.tot.decided === S.tot.total) mode = 'finish';
    celebrate = true;
    saver.schedule(100);
    render();
    toast(`Marked ${plural(ids.length, 'card')} as ${a.label}`, 'Undo', doUndo, 6000);
  }
  async function submit(btn) {
    const S = stats();
    const summary = {}; actions.forEach((a) => { summary[a.key] = S.tot.by[a.key]; });
    summary.undecided = S.tot.total - S.tot.decided;
    btn && (btn.disabled = true, btn.innerHTML = 'Sending…');
    $('#toasts').innerHTML = '';
    submitted = new Date().toISOString();
    saver.schedule(0);
    const ok = await saver.flush();
    if (!ok) { submitted = null; toast("Couldn't reach the cockpit — your answers are kept. Try again in a moment."); render(); return; }
    try {
      await api.send('POST', '/api/submit/' + enc(name), { summary });
    } catch (e) {
      submitted = null; saver.schedule(); toast("Couldn't send — check the cockpit is running, then try again."); render(); return;
    }
    mode = 'sent';
    render();
    stopAuto = autoReturn($('.panel', stackEl));
    loadState().then(() => { if (isLive()) renderStrip(name); });
  }

  /* ---- events */
  main.addEventListener('click', onClick);
  function onClick(e) {
    const t = e.target.closest('button, a'); if (!t || !main.contains(t)) return;
    if (t.dataset.act) return decide(t.dataset.act);
    if (t.dataset.pile) return switchPile(t.dataset.pile);
    if (t.dataset.pileGo) { pile = t.dataset.pileGo; mode = 'cards'; const l = pileCards[pile]; C[pile] = Math.max(0, l.findIndex((c) => !D[c.id])); enterAnim = 'promote'; saver.schedule(800); return render(); }
    if (t.dataset.bulk) return bulk(t.dataset.bulk);
    const nav = t.dataset.nav;
    if (nav === 'back') back();
    else if (nav === 'skip') skip();
    else if (nav === 'undo') doUndo();
    else if (nav === 'finish') { mode = 'finish'; render(); }
    else if (nav === 'submit') submit(t);
    else if (nav === 'back-to-cards') { mode = 'cards'; const l = pileCards[pile]; const f = l.findIndex((c) => !D[c.id]); C[pile] = f >= 0 ? f : 0; render(); }
    else if (nav === 'reopen') { stopAuto(); mode = 'cards'; submitted = null; saver.schedule(); render(); }
    else if (nav === 'restart') { C[pile] = 0; enterAnim = 'promote'; render(); }
    else if (nav === 'first-skipped') { const l = pileCards[pile]; C[pile] = Math.max(0, l.findIndex((c) => !D[c.id])); enterAnim = 'promote'; render(); }
  }
  // mobile bar lives outside .deck but inside main — same handler covers it
  function onKey(e) {
    if (e.defaultPrevented || $('.modal-back')) return;
    const tg = e.target; if (tg && (tg.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(tg.tagName))) return;
    const k = e.key.toLowerCase();
    if ((e.metaKey || e.ctrlKey) && k === 'z') { e.preventDefault(); doUndo(); return; }
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (k === 'arrowleft') { e.preventDefault(); back(); return; }
    if (k === 'arrowright') { e.preventDefault(); skip(); return; }
    if (k === 'z') { e.preventDefault(); doUndo(); return; }
    if (k === 'enter' && document.activeElement && document.activeElement.tagName === 'BUTTON') return;
    if (k === 'enter') { const p = $('.panel .btn.primary', main); if (p) { e.preventDefault(); p.click(); } return; }
    if (mode === 'cards' && byHot[k]) { e.preventDefault(); decide(byHot[k].key); return; }
    if (/^[1-9]$/.test(k) && buckets[Number(k) - 1]) { e.preventDefault(); switchPile(buckets[Number(k) - 1].key); }
  }
  document.addEventListener('keydown', onKey);

  /* ---- swipe */
  function bindDrag() {
    const el = stackEl.querySelector('.c.p0'); if (!el) return;
    let sx = 0, sy = 0, dx = 0, dy = 0, t0 = 0, active = false, pid = null, cur = null;
    const W = () => el.getBoundingClientRect().width;
    el.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || e.target.closest('a, button')) return;
      active = true; pid = e.pointerId; sx = e.clientX; sy = e.clientY; dx = dy = 0; t0 = performance.now();
      try { el.setPointerCapture(pid); } catch (err) { /* synthetic or already-released pointer */ }
      el.classList.remove('promote', 'returning');
      el.classList.add('dragging');
    });
    el.addEventListener('pointermove', (e) => {
      if (!active || e.pointerId !== pid) return;
      dx = e.clientX - sx; dy = e.clientY - sy;
      el.style.transform = `translate(${dx}px, ${dy}px) rotate(${dx * 0.05}deg)`;
      const horiz = Math.abs(dx) >= Math.abs(dy);
      const dir = horiz ? (dx > 0 ? 'right' : 'left') : (dy < 0 ? 'up' : 'down');
      const dist = horiz ? Math.abs(dx) : Math.abs(dy);
      const th = Math.min(130, W() * 0.3);
      cur = dist > 12 ? { dir, a: bySwipe[dir], p: dist / th } : null;
      washFor(el, cur && cur.a, dir, cur ? cur.p * 1.1 : 0);
    });
    const end = (e) => {
      if (!active || e.pointerId !== pid) return;
      active = false;
      const dt = performance.now() - t0;
      const horiz = Math.abs(dx) >= Math.abs(dy);
      const dist = horiz ? Math.abs(dx) : Math.abs(dy);
      const v = dist / Math.max(1, dt);
      const go = cur && cur.a && (cur.p >= 1 || (v > 0.6 && dist > 50));
      if (go) {
        decide(cur.a.key, { fromTransform: el.style.transform });
      } else {
        el.classList.remove('dragging');
        el.style.transition = 'transform .32s cubic-bezier(.25,1.35,.4,1)';
        el.style.transform = '';
        washFor(el, null);
        setTimeout(() => { el.style.transition = ''; }, 340);
        if (cur && !cur.a && dist > 40) toast(`No action for swipe ${cur.dir}`);
      }
      cur = null;
    };
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
  }

  render();
  view.beacon = () => saver.beacon();
  view.cleanup = () => { stopAuto(); document.removeEventListener('keydown', onKey); main.removeEventListener('click', onClick); saver.stop(); };
}

/* ================================================================ REVIEW */
const TYPE_NOUN = { merge: ['merge', 'merges'], edit: ['edit', 'edits'], toggle: ['fix', 'fixes'], form: ['filled in', 'filled in'] };
const ck = (checked, attrs = '', cls = '') => `<label class="ck ${cls}"><input type="checkbox" ${checked ? 'checked' : ''} ${attrs}><span>${icon('check')}</span></label>`;

async function viewReview(r, isLive) {
  const name = r.name;
  skeleton();
  const [rv, saved] = await Promise.all([api.get('/api/review/' + enc(name)), api.get('/api/decisions/' + enc(name)).catch((e) => { if (e instanceof NotFound) return {}; throw e; }), loadState()]);
  if (!isLive()) return;
  taskCrumb('review', name, rv.title);
  const sections = (rv.sections || []).filter((s) => s && s.key);
  const local = pendingLocal(name, saved);
  const src = (local || saved || {}).sections || {};
  let submitted = (local || saved || {}).submitted || null;
  const reopened = consumeEdit(r) && !!submitted;
  if (reopened) submitted = null;
  let stopAuto = () => {};
  /* A list longer than this starts folded to one summary line, whatever the file says. */
  const LONG = 12;

  /* model: full decisions object, every item explicit */
  const M = {};
  for (const s of sections) {
    const sv = src[s.key] || {}; const out = (M[s.key] = {});
    for (const it of s.items || []) {
      const p = sv[it.id] || {};
      const def = it.default !== false;
      if (s.type === 'merge') {
        const ids = (it.cards || []).map((c) => c.id);
        out[it.id] = { on: typeof p.on === 'boolean' ? p.on : def, survivor: ids.includes(p.survivor) ? p.survivor : (ids.includes(it.survivor) ? it.survivor : ids[0]) };
      } else if (s.type === 'edit') {
        const vals = {}; for (const c of s.columns || []) vals[c.key] = (p.values && typeof p.values[c.key] === 'string') ? p.values[c.key] : ((it.values || {})[c.key] ?? '');
        out[it.id] = { on: typeof p.on === 'boolean' ? p.on : def, values: vals };
      } else if (s.type === 'toggle') {
        out[it.id] = { on: typeof p.on === 'boolean' ? p.on : def };
      } else if (s.type === 'form') {
        const vals = {}; const pv = p.values || it.values || {};
        for (const c of s.columns || []) if (typeof pv[c.key] === 'string' && pv[c.key] !== '') vals[c.key] = pv[c.key];
        out[it.id] = { values: vals, delete: !!p.delete };
      } else {
        out[it.id] = { on: typeof p.on === 'boolean' ? p.on : def };
      }
    }
  }
  const getData = () => { const o = { kind: 'review', sections: M }; if (submitted) o.submitted = submitted; return o; };
  const saver = makeSaver(name, getData);
  if (local || reopened) saver.schedule(50);
  const expanded = new Set();   // long / collapsed toggle sections the user unfolded
  const openRows = new Set();   // form rows whose inputs are showing
  const rowKey = (sec, id) => `${sec}\u0000${id}`;
  const fmCount = (s) => { const c = count(s); const all = (s.items || []).length; return `${fmt(c.n)} of ${fmt(all)} filled in${c.del ? ` · ${fmt(c.del)} to delete` : ''}`; };

  function count(s) {
    const items = Object.values(M[s.key] || {});
    if (s.type === 'form') return { n: items.filter((v) => Object.keys(v.values).length && !v.delete).length, del: items.filter((v) => v.delete).length };
    return { n: items.filter((v) => v.on).length };
  }
  function summaryParts() {
    const parts = [];
    // several sections of the same kind would read "27 fixes · 0 fixes · 0 fixes": add them up instead
    const kinds = sections.map((s) => s.type);
    if (new Set(kinds).size < kinds.length) {
      let n = 0, del = 0;
      for (const s of sections) { const c = count(s); n += c.n; del += c.del || 0; }
      parts.push(n ? `<span><b>${fmt(n)}</b> ${n === 1 ? 'change' : 'changes'} ticked</span>` : '<span>Nothing ticked on this page</span>');
      if (del) parts.push(`<span><b>${fmt(del)}</b> to delete</span>`);
      return parts;
    }
    for (const s of sections) {
      const c = count(s); const [one, many] = TYPE_NOUN[s.type] || ['change', 'changes'];
      if (s.type === 'form') { if (c.n) parts.push(`<span><b>${fmt(c.n)}</b> ${one}</span>`); if (c.del) parts.push(`<span><b>${fmt(c.del)}</b> to delete</span>`); }
      else if (c.n) parts.push(`<span><b>${fmt(c.n)}</b> ${c.n === 1 ? one : many}</span>`);
    }
    if (!parts.length) parts.push('<span>Nothing ticked on this page</span>');
    return parts;
  }
  function summaryObj() {
    const o = {};
    for (const s of sections) { const c = count(s); o[s.key] = c.n; if (s.type === 'form' && c.del) o[s.key + '_delete'] = c.del; }
    return o;
  }

  function secHTML(s) {
    const items = s.items || [];
    const c = count(s);
    const head = (tools = '') => `<div class="rv-sec-h"><div><h2>${esc(s.title || s.key)}</h2>${s.hint ? `<p>${esc(s.hint)}</p>` : ''}</div>${tools ? `<div class="tools">${tools}</div>` : ''}</div>`;
    const why = (t) => (t ? `<div class="why">${icon('pencil', 'i-sm')}<span>${esc(t)}</span></div>` : '');
    if (!items.length) return `<section class="rv-sec" id="sec-${esc(s.key)}">${head()}<p class="empty-line">Nothing in this section.</p></section>`;
    let body = '';
    if (s.type === 'merge') {
      body = `<div class="rv-list">${items.map((it) => {
        const d = M[s.key][it.id];
        return `<div class="rv-item ${d.on ? '' : 'off'}" data-sec="${esc(s.key)}" data-id="${esc(it.id)}">${ck(d.on, `data-on aria-label="Merge ${esc((it.cards || []).map((x) => x.title).join(' and '))}"`)}
          <div class="rv-body"><div class="mg">${(it.cards || []).map((cd) => `<button type="button" class="mc ${cd.id === d.survivor ? 'surv' : ''}" data-surv="${esc(cd.id)}" aria-pressed="${cd.id === d.survivor}" ${d.on ? '' : 'tabindex="-1"'}>
            <span class="mtag">${cd.id === d.survivor ? 'Keeps' : 'Merged in'}</span><span class="mt">${esc(cd.title)}</span>${(cd.lines || []).map((l) => `<span class="ml">${esc(l)}</span>`).join('')}</button>`).join('')}</div>
          ${why(it.why)}</div></div>`;
      }).join('')}</div>`;
    } else if (s.type === 'edit') {
      const cols = s.columns || [];
      body = `<div class="rv-list">${items.map((it) => {
        const d = M[s.key][it.id];
        return `<div class="rv-item ${d.on ? '' : 'off'}" data-sec="${esc(s.key)}" data-id="${esc(it.id)}">${ck(d.on, `data-on aria-label="Apply change for ${esc(it.label)}"`)}
          <div class="rv-body"><div class="ed-label"><span class="muted">Now:</span><span class="cur">${esc(it.label)}</span>${it.sub ? `<span class="sub">${esc(it.sub)}</span>` : ''}</div>
          <div class="fields">${cols.map((col) => `<label class="fld"><span>${esc(col.label)}</span><input type="text" data-col="${esc(col.key)}" value="${esc(d.values[col.key])}" ${d.on ? '' : 'disabled'} autocomplete="off" spellcheck="false"></label>`).join('')}</div>
          ${why(it.why)}</div></div>`;
      }).join('')}</div>`;
    } else if (s.type === 'toggle') {
      const on = c.n, all = items.length;
      const fold = !!s.collapsed || all > LONG;
      const open = !fold || expanded.has(s.key);
      // short lists keep the tick-all box in the heading; folded ones get a bar that is always in reach
      const tools = s.bulk_toggle && !fold ? `<label style="display:flex;align-items:center;gap:6px;font-size:14px;color:var(--ink-2)">${ck(on === all, `data-all="${esc(s.key)}" ${on > 0 && on < all ? 'data-indet' : ''} aria-label="Toggle all in ${esc(s.title)}"`)}<span>All <span class="muted num">${on}/${all}</span></span></label>` : '';
      const row = (it) => {
        const d = M[s.key][it.id];
        return `<div class="tg-row ${d.on ? '' : 'off'}" data-sec="${esc(s.key)}" data-id="${esc(it.id)}">${ck(d.on, `data-on aria-label="${esc(it.label)}: ${esc(it.before)} to ${esc(it.after)}"`)}
          <span class="lb">${esc(it.label)}</span><span class="ba"><span class="bf">${esc(it.before)}</span>${icon('arrow', 'i-sm')}<span class="af">${esc(it.after)}</span></span></div>`;
      };
      if (!fold) body = `<div class="tg-box">${items.map(row).join('')}</div>`;
      else {
        const canBulk = !!s.bulk_toggle || all > LONG;
        const tally = on === 0 ? 'none ticked' : on === all ? 'all ticked' : `${fmt(on)} ticked`;
        const bar = `<div class="tg-bar ${open ? 'open' : ''}"><span class="tg-sum" aria-live="polite"><b class="num">${fmt(all)}</b> ${all === 1 ? 'row' : 'rows'} — ${tally}</span>
          <span class="tg-tools">${canBulk ? `<button type="button" class="btn sm" data-allset="${esc(s.key)}" data-v="1" ${on === all ? 'disabled' : ''}>Tick all</button><button type="button" class="btn sm" data-allset="${esc(s.key)}" data-v="0" ${on === 0 ? 'disabled' : ''}>Untick all</button>` : ''}
          ${open ? `<button type="button" class="btn sm" data-collapse="${esc(s.key)}" aria-expanded="true">Hide ${icon('up', 'i-sm')}</button>` : `<button type="button" class="btn sm" data-expand="${esc(s.key)}" aria-expanded="false">Show all ${fmt(all)} ${icon('down', 'i-sm')}</button>`}</span></div>`;
        if (!open) {
          // every row makes the same change (e.g. "add a Telegram link")? then the names are the useful preview
          const same = items.length > 1 && items.every((it) => it.before === items[0].before && it.after === items[0].after);
          const sample = same ? `${esc(items[0].before)} → ${esc(items[0].after)}: ${items.slice(0, 3).map((it) => esc(it.label)).join(', ')}`
            : items.slice(0, 2).map((it) => `${esc(it.before)} → ${esc(it.after)}`).join(' · ');
          body = `<div class="tg-box">${bar}<div class="tg-sample">${sample}${all > (same ? 3 : 2) ? (same ? ', …' : ' · …') : ''}</div></div>`;
        } else {
          body = `<div class="tg-box">${bar}${items.map(row).join('')}<div class="tg-collapsed" style="justify-content:center"><button type="button" class="btn ghost sm" data-collapse="${esc(s.key)}">Hide ${icon('up', 'i-sm')}</button></div></div>`;
        }
      }
      return `<section class="rv-sec" id="sec-${esc(s.key)}">${head(tools)}${body}</section>`;
    } else if (s.type === 'form') {
      const cols = s.columns || [];
      // one line per person; the blanks only appear for the row being filled in
      body = `<div class="rv-list fm-list">${items.map((it) => {
        const d = M[s.key][it.id];
        const open = !d.delete && openRows.has(rowKey(s.key, it.id));
        const vals = cols.map((col) => d.values[col.key]).filter(Boolean);
        const aff = d.delete ? '<span class="fm-state">Will be deleted</span>'
          : open ? `<span class="fm-add">Done ${icon('up', 'i-sm')}</span>`
          : vals.length ? `<span class="fm-sum">${vals.map(esc).join(' · ')}</span><span class="fm-add">${icon('pencil', 'i-sm')} Edit</span>`
          : `<span class="fm-add">${icon('pencil', 'i-sm')} <span>Add<span class="fm-w"> details</span></span></span>`;
        return `<div class="rv-item fm ${d.delete ? 'del' : ''} ${open ? 'open' : ''} ${vals.length ? 'filled' : ''}" data-sec="${esc(s.key)}" data-id="${esc(it.id)}">
          <div class="fm-line"><button type="button" class="fm-tog" data-fm-open aria-expanded="${open}" ${d.delete ? 'disabled' : ''}>
            <span class="cur">${esc(it.label)}</span>${it.sub ? `<span class="sub num">${esc(it.sub)}</span>` : ''}${aff}</button>
          ${it.allow_delete ? `<label class="fm-del">${ck(d.delete, `data-del aria-label="Delete ${esc(it.label)}"`, 'neg')}<span>Delete</span></label>` : ''}</div>
          ${open ? `<div class="fm-open"><div class="fields">${cols.map((col) => `<label class="fld"><span>${esc(col.label)}</span><input type="text" data-col="${esc(col.key)}" value="${esc(d.values[col.key] || '')}" placeholder="…" autocomplete="off" enterkeyhint="done"></label>`).join('')}</div>${why(it.why)}</div>` : ''}</div>`;
      }).join('')}</div>`;
      return `<section class="rv-sec" id="sec-${esc(s.key)}">${head(`<span class="fm-count num" data-fm-count="${esc(s.key)}">${fmCount(s)}</span>`)}${body}</section>`;
    } else {
      body = `<div class="tg-box">${items.map((it) => { const d = M[s.key][it.id]; return `<div class="tg-row ${d.on ? '' : 'off'}" data-sec="${esc(s.key)}" data-id="${esc(it.id)}">${ck(d.on, 'data-on')}<span class="lb">${esc(it.label || it.id)}</span><span class="ba">${esc(it.sub || '')}</span></div>`; }).join('')}</div>`;
    }
    return `<section class="rv-sec" id="sec-${esc(s.key)}">${head()}${body}</section>`;
  }
  function navHTML() {
    return sections.map((s) => { const c = count(s); return `<a href="#sec-${esc(s.key)}" data-jump="${esc(s.key)}">${esc(s.title || s.key)} <span class="n">${s.type === 'form' ? fmt((s.items || []).length) : `${fmt(c.n)}/${fmt((s.items || []).length)}`}</span></a>`; }).join('');
  }
  function footHTML() {
    return `<div class="sfoot-in"><div class="sum" aria-live="polite">${summaryParts().join('<span class="sep">·</span>')}</div>
      <button type="button" class="btn primary lg" id="rv-submit">${icon('send')} ${esc(rv.submit_label || 'Send to Claude')}</button></div>`;
  }
  function renderSent() {
    main.innerHTML = `<div class="page"><div class="panel static celebrate" role="status">${postmark()}
      <h2>Sent — Claude is on it</h2><p>${summaryParts().join(' · ')}</p><p>Progress shows up on the journey page.</p>
      <div class="cta"><a class="btn primary lg" href="#/">Back to the journey ${icon('arrow')}</a><button type="button" class="linkish" id="reopen">Change my answers</button></div></div></div>`;
    $('#reopen').onclick = () => { stopAuto(); submitted = null; saver.schedule(); renderAll(); };
  }
  function renderAll() {
    if (submitted) return renderSent();
    main.innerHTML = `<div class="page rv-page ${sections.length > 1 ? 'has-nav' : ''}" style="padding-bottom:40px">
      <div class="rv-head"><h1>${esc(rv.title || 'Review the changes')}</h1>${rv.subtitle ? `<p class="lede">${esc(rv.subtitle)}</p>` : ''}</div>
      ${sections.length > 1 ? `<nav class="rv-nav" id="rv-nav" aria-label="Sections">${navHTML()}</nav>` : ''}
      <div id="rv-secs">${sections.map(secHTML).join('') || '<p class="empty-line">Nothing to review.</p>'}</div>
    </div><div class="sfoot" id="rv-foot">${footHTML()}</div>`;
    $$('input[data-indet]').forEach((i) => { i.indeterminate = true; });
    observeNav();
  }
  function refreshChrome() {
    const nav = $('#rv-nav'); if (nav) { const on = $('a.on', nav); const k = on && on.dataset.jump; nav.innerHTML = navHTML(); if (k) { const a = $(`a[data-jump="${CSS.escape(k)}"]`, nav); a && a.classList.add('on'); } }
    $('#rv-foot').innerHTML = footHTML();
    $$('[data-fm-count]', main).forEach((el) => { const s = sections.find((x) => x.key === el.dataset.fmCount); if (s) el.textContent = fmCount(s); });
  }
  function rerenderSection(key) {
    const s = sections.find((x) => x.key === key); const el = $(`#sec-${CSS.escape(key)}`);
    if (!s || !el) return;
    const fEl = document.activeElement; const fSel = fEl && fEl.closest('[data-id]') && fEl.matches('input') ? [fEl.closest('[data-id]').dataset.id, fEl.dataset.col || (fEl.hasAttribute('data-on') ? 'on' : fEl.hasAttribute('data-del') ? 'del' : '')] : null;
    el.outerHTML = secHTML(s);
    $$(`#sec-${CSS.escape(key)} input[data-indet]`).forEach((i) => { i.indeterminate = true; });
    if (fSel) { const row = $(`#sec-${CSS.escape(key)} [data-id="${CSS.escape(fSel[0])}"]`); const inp = row && (fSel[1] === 'on' ? $('input[data-on]', row) : fSel[1] === 'del' ? $('input[data-del]', row) : $(`input[data-col="${CSS.escape(fSel[1])}"]`, row)); inp && inp.focus(); }
  }
  let io;
  function observeNav() {
    const nav = $('#rv-nav'); if (!nav || !('IntersectionObserver' in window)) return;
    io && io.disconnect();
    io = new IntersectionObserver((ents) => {
      ents.forEach((en) => { if (en.isIntersecting) { $$('a', nav).forEach((a) => a.classList.toggle('on', a.dataset.jump === en.target.id.slice(4))); } });
    }, { rootMargin: '-35% 0px -60% 0px' });
    $$('.rv-sec').forEach((s) => io.observe(s));
    if (!$('a.on', nav) && $('a', nav)) $('a', nav).classList.add('on');
  }

  const changed = () => { submitted = null; saver.schedule(); refreshChrome(); };
  function onChange(e) {
    const t = e.target; const row = t.closest('[data-id]');
    if (t.dataset.all) {
      const s = sections.find((x) => x.key === t.dataset.all);
      for (const it of s.items || []) M[s.key][it.id].on = t.checked;
      rerenderSection(s.key); changed(); return;
    }
    if (!row) return;
    const d = M[row.dataset.sec][row.dataset.id];
    if (t.hasAttribute('data-on')) { d.on = t.checked; rerenderSection(row.dataset.sec); changed(); }
    else if (t.hasAttribute('data-del')) { d.delete = t.checked; if (d.delete) openRows.delete(rowKey(row.dataset.sec, row.dataset.id)); rerenderSection(row.dataset.sec); changed(); }
  }
  function onInput(e) {
    const t = e.target; if (!t.dataset.col) return;
    const row = t.closest('[data-id]'); const s = sections.find((x) => x.key === row.dataset.sec);
    const d = M[s.key][row.dataset.id];
    if (s.type === 'form') { if (t.value.trim()) d.values[t.dataset.col] = t.value; else delete d.values[t.dataset.col]; }
    else d.values[t.dataset.col] = t.value;
    changed();
  }
  async function onClick(e) {
    const t = e.target.closest('button, a'); if (!t) return;
    if (t.dataset.surv) {
      const row = t.closest('[data-id]'); const d = M[row.dataset.sec][row.dataset.id];
      if (!d.on) { d.on = true; }
      d.survivor = t.dataset.surv; rerenderSection(row.dataset.sec);
      const b = $(`#sec-${CSS.escape(row.dataset.sec)} [data-id="${CSS.escape(row.dataset.id)}"] [data-surv="${CSS.escape(t.dataset.surv)}"]`); b && b.focus();
      changed(); return;
    }
    if (t.hasAttribute('data-fm-open')) { const row = t.closest('[data-id]'); toggleRow(row.dataset.sec, row.dataset.id); return; }
    if (t.dataset.allset) {
      const s = sections.find((x) => x.key === t.dataset.allset); const v = t.dataset.v === '1';
      for (const it of s.items || []) M[s.key][it.id].on = v;
      rerenderSection(s.key); changed();
      const b = $(`#sec-${CSS.escape(s.key)} [data-allset]:not([disabled])`); b && b.focus({ preventScroll: true });
      announce(v ? `All ${(s.items || []).length} ticked` : 'None ticked');
      return;
    }
    if (t.dataset.expand) { const k = t.dataset.expand; expanded.add(k); rerenderSection(k); const b = $(`#sec-${CSS.escape(k)} .tg-bar [data-collapse]`); b && b.focus({ preventScroll: true }); return; }
    if (t.dataset.collapse) { const k = t.dataset.collapse; expanded.delete(k); rerenderSection(k); $(`#sec-${CSS.escape(k)}`).scrollIntoView({ block: 'start' }); const b = $(`#sec-${CSS.escape(k)} [data-expand]`); b && b.focus({ preventScroll: true }); return; }
    if (t.dataset.jump) { e.preventDefault(); const el = $(`#sec-${CSS.escape(t.dataset.jump)}`); el && el.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'start' }); return; }
    if (t.id === 'rv-submit') {
      t.disabled = true; t.textContent = 'Sending…';
      submitted = new Date().toISOString();
      saver.schedule(0);
      if (!(await saver.flush())) { submitted = null; toast("Couldn't reach the cockpit — your answers are kept. Try again in a moment."); refreshChrome(); return; }
      try { await api.send('POST', '/api/submit/' + enc(name), { summary: summaryObj() }); }
      catch (err) { submitted = null; saver.schedule(); toast("Couldn't send — check the cockpit is running, then try again."); refreshChrome(); return; }
      renderSent(); scrollTo(0, 0);
      stopAuto = autoReturn($('.panel', main));
      loadState().then(() => { if (isLive()) renderStrip(name); });
    }
  }
  function toggleRow(sec, id, focusAfter = true) {
    const k = rowKey(sec, id); const opening = !openRows.has(k);
    if (opening) openRows.add(k); else openRows.delete(k);
    rerenderSection(sec);
    const row = $(`#sec-${CSS.escape(sec)} [data-id="${CSS.escape(id)}"]`);
    if (!row || !focusAfter) return row;
    const f = opening ? $('input[data-col]', row) : $('.fm-tog', row);
    f && f.focus({ preventScroll: !opening });
    return row;
  }
  /* In an open form row: Enter = done, and on to the next person; Escape = just close. */
  function onKeydown(e) {
    const t = e.target; if (!t.matches || !t.matches('.rv-item.fm input[data-col]')) return;
    if (e.key !== 'Enter' && e.key !== 'Escape') return;
    if (e.isComposing) return;
    e.preventDefault();
    const row = t.closest('[data-id]'); const sec = row.dataset.sec; const id = row.dataset.id;
    const closed = toggleRow(sec, id, e.key === 'Escape');
    if (e.key !== 'Enter' || !closed) return;
    let nx = closed.nextElementSibling;
    while (nx && nx.classList.contains('del')) nx = nx.nextElementSibling;
    if (nx) toggleRow(sec, nx.dataset.id); else { const b = $('.fm-tog', closed); b && b.focus(); }
  }
  main.addEventListener('change', onChange);
  main.addEventListener('input', onInput);
  main.addEventListener('click', onClick);
  main.addEventListener('keydown', onKeydown);
  renderAll();
  view.beacon = () => saver.beacon();
  view.cleanup = () => { stopAuto(); main.removeEventListener('change', onChange); main.removeEventListener('input', onInput); main.removeEventListener('click', onClick); main.removeEventListener('keydown', onKeydown); io && io.disconnect(); saver.stop(); };
}

/* ================================================================ GALLERY */
async function viewGallery(r, isLive) {
  const name = r.name;
  skeleton();
  const [g, saved] = await Promise.all([api.get('/api/gallery/' + enc(name)), api.get('/api/decisions/' + enc(name)).catch((e) => { if (e instanceof NotFound) return {}; throw e; }), loadState()]);
  if (!isLive()) return;
  taskCrumb('gallery', name, g.title);
  const act = g.toggle_action || { key: 'remove', label: 'Remove' };
  const items = g.items || [];
  const local = pendingLocal(name, saved);
  const src = local || saved || {};
  const D = {};
  const ids = new Set(items.map((i) => i.id));
  for (const [k, v] of Object.entries(src.decisions || {})) if (ids.has(k) && v === act.key) D[k] = v;
  let submitted = src.submitted || null;
  const reopened = consumeEdit(r) && !!submitted;
  if (reopened) submitted = null;
  let stopAuto = () => {};
  const getData = () => { const o = { kind: 'gallery', decisions: D }; if (submitted) o.submitted = submitted; return o; };
  const saver = makeSaver(name, getData);
  if (local || reopened) saver.schedule(50);
  const n = () => Object.keys(D).length;
  const label = act.label || act.key;

  function foot() {
    const c = n();
    return `<div class="sfoot-in"><div class="sum" aria-live="polite">${c ? `<span><b>${fmt(c)}</b> marked to ${esc(label.toLowerCase())}</span><span class="sep">·</span><span><b>${fmt(items.length - c)}</b> look fine</span>` : `<span>All ${fmt(items.length)} look fine? Tap any that don't.</span>`}</div>
      <div style="display:flex;gap:8px;align-items:center;justify-content:flex-end">${c ? '<button type="button" class="btn ghost" id="g-clear">Clear</button>' : ''}<button type="button" class="btn primary lg" id="g-submit">${icon('send')} ${c ? 'Send to Claude' : 'All good — send'}</button></div></div>`;
  }
  function renderSent() {
    main.innerHTML = `<div class="page"><div class="panel static celebrate" role="status">${postmark()}
      <h2>Sent — Claude is on it</h2><p>${n() ? `${plural(n(), 'photo')} marked to ${esc(label.toLowerCase())}.` : 'All photos approved.'} Progress shows up on the journey page.</p>
      <div class="cta"><a class="btn primary lg" href="#/">Back to the journey ${icon('arrow')}</a><button type="button" class="linkish" id="reopen">Change my answers</button></div></div></div>`;
    $('#reopen').onclick = () => { stopAuto(); submitted = null; saver.schedule(); render(); };
  }
  function render() {
    if (submitted) return renderSent();
    if (!items.length) {
      main.innerHTML = `<section class="state"><div class="art">${icon('gallery')}</div><h1>No photos to check</h1><p>There's nothing in this set.</p><div class="row"><a class="btn primary" href="#/">${icon('back')} Back to the journey</a></div></section>`;
      return;
    }
    main.innerHTML = `<div class="page" style="padding-bottom:40px">
      <div class="rv-head"><h1>${esc(g.title || 'Check the photos')}</h1><p class="lede">${esc(g.subtitle || `Tap any photo to mark it “${label}”.`)}</p></div>
      <div class="gal" role="list">${items.map((it) => `<button type="button" role="listitem" class="gi" data-id="${esc(it.id)}" aria-pressed="${!!D[it.id]}" aria-label="${esc(it.title)} — ${D[it.id] ? `marked ${esc(label)}` : 'looks fine'}">
        <span class="ph">${safeSrc(it.src) ? `<img src="${esc(safeSrc(it.src))}" alt="" loading="lazy" draggable="false">` : avatarHTML({ id: it.id, title: it.title })}<span class="x">${icon('x')}</span></span>
        <span class="gt">${esc(it.title)}</span>${it.sub ? `<span class="gs">${esc(it.sub)}</span>` : ''}</button>`).join('')}</div>
    </div><div class="sfoot" id="g-foot">${foot()}</div>`;
  }
  async function onClick(e) {
    const gi = e.target.closest('.gi');
    if (gi) {
      const id = gi.dataset.id;
      if (D[id]) delete D[id]; else D[id] = act.key;
      gi.setAttribute('aria-pressed', String(!!D[id]));
      gi.setAttribute('aria-label', `${gi.querySelector('.gt').textContent} — ${D[id] ? `marked ${label}` : 'looks fine'}`);
      submitted = null; saver.schedule(); $('#g-foot').innerHTML = foot(); return;
    }
    const t = e.target.closest('button'); if (!t) return;
    if (t.id === 'g-clear') {
      const prev = { ...D }; for (const k of Object.keys(D)) delete D[k];
      saver.schedule(); render(); toast('Cleared all marks', 'Undo', () => { Object.assign(D, prev); saver.schedule(); render(); });
    } else if (t.id === 'g-submit') {
      t.disabled = true; t.textContent = 'Sending…';
      submitted = new Date().toISOString(); saver.schedule(0);
      if (!(await saver.flush())) { submitted = null; toast("Couldn't reach the cockpit — your answers are kept. Try again in a moment."); $('#g-foot').innerHTML = foot(); return; }
      try { await api.send('POST', '/api/submit/' + enc(name), { summary: { [act.key]: n(), keep: items.length - n() } }); }
      catch (err) { submitted = null; saver.schedule(); toast("Couldn't send — check the cockpit is running, then try again."); $('#g-foot').innerHTML = foot(); return; }
      renderSent(); scrollTo(0, 0);
      stopAuto = autoReturn($('.panel', main));
      loadState().then(() => { if (isLive()) renderStrip(name); });
    }
  }
  main.addEventListener('click', onClick);
  render();
  view.beacon = () => saver.beacon();
  view.cleanup = () => { stopAuto(); main.removeEventListener('click', onClick); saver.stop(); };
}

/* ---------------------------------------------------------------- boot */
route();
})();
