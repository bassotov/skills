// Body statements only — common.py wraps this in an async function.
// Purpose: get a JS-heavy marketing page into a state where a full-page
// screenshot and a computed-style walk both see the REAL design.
// Without this, scroll-animated sites screenshot as a stack of blank gaps.

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const report = { consentClicked: [], junkRemoved: 0, revealed: 0, fixedPinned: 0, fixedHidden: 0 };

// ---------------------------------------------------------------- 1. consent
// Answer the banner BEFORE removing anything — many sites lock scrolling until
// consent is given, which would break the scroll pass below.
// Prefer "reject" / "necessary only": it closes the banner just as well.
const REJECT_RE = /^(reject|reject all|decline|decline all|deny|refuse|necessary only|only necessary|essential only|use necessary cookies only|alle ablehnen|ablehnen|tout refuser|rechazar todo)$/i;
const ACCEPT_RE = /^(accept|accept all|allow all|agree|i agree|got it|ok|okay|understood|allow cookies|accept cookies|accept all cookies|alles akzeptieren|alle akzeptieren|tout accepter|aceptar todo)$/i;
const buttons = [...document.querySelectorAll('button, a[role="button"], [role="button"], input[type="submit"]')];
const labelOf = (el) => (el.innerText || el.value || '').trim();
const consent = buttons.find((el) => REJECT_RE.test(labelOf(el))) || buttons.find((el) => ACCEPT_RE.test(labelOf(el)));
if (consent) { try { consent.click(); report.consentClicked.push(labelOf(consent)); } catch (e) {} }
await sleep(400);

// ------------------------------------------------------------------- 2. junk
const JUNK = [
  '#onetrust-consent-sdk', '#onetrust-banner-sdk', '.onetrust-pc-dark-filter',
  '#CybotCookiebotDialog', '#CybotCookiebotDialogBodyUnderlay',
  '#cookiescript_injected', '#cookie-law-info-bar', '#usercentrics-root',
  '#axeptio_overlay', '#axeptio_main_button', '.cc-window', '.cky-consent-container',
  '[class*="cookie-consent" i]', '[class*="cookie-banner" i]', '[id*="cookie-banner" i]',
  '[class*="CookieBanner" i]', '[aria-label*="cookie" i]', '[data-testid*="cookie" i]',
  '#hubspot-messages-iframe-container', '.intercom-lightweight-app', '#intercom-container',
  '#drift-widget-container', '#crisp-chatbox', '.grecaptcha-badge',
  '#launcher', '.zEWidget-launcher', '[id^="tawk"]', '#chat-widget-container',
];
for (const sel of JUNK) {
  try { document.querySelectorAll(sel).forEach((el) => { el.remove(); report.junkRemoved++; }); } catch (e) {}
}

// Restore scrolling if a consent modal locked it
document.documentElement.style.setProperty('overflow', 'visible', 'important');
document.body.style.setProperty('overflow', 'visible', 'important');
document.body.style.setProperty('position', 'static', 'important');

// ------------------------------------------------------------ 3. eager media
for (const img of document.querySelectorAll('img')) {
  img.loading = 'eager';
  if (img.dataset.src && !img.src) img.src = img.dataset.src;
  if (img.dataset.srcset && !img.srcset) img.srcset = img.dataset.srcset;
  if (img.dataset.lazySrc && !img.src) img.src = img.dataset.lazySrc;
}
for (const f of document.querySelectorAll('iframe[data-src]')) {
  if (!f.src) f.src = f.dataset.src;
}

// ------------------------------------------------------- 4. full scroll pass
// This is what actually fires the IntersectionObservers behind every
// "fade up on scroll" section. Stepped, not jumped — observers with a
// threshold need the element to genuinely pass through the viewport.
document.documentElement.style.setProperty('scroll-behavior', 'auto', 'important'); // or every scrollTo below glides
document.body.style.setProperty('scroll-behavior', 'auto', 'important');
const pageH = () => Math.max(
  document.body.scrollHeight, document.documentElement.scrollHeight,
  document.body.offsetHeight, document.documentElement.offsetHeight,
);
const step = Math.max(300, Math.floor(window.innerHeight * 0.75));
let y = 0;
let guard = 0;
while (y < pageH() && guard++ < 200) {
  window.scrollTo(0, y);
  await sleep(170);
  y += step;
}
window.scrollTo(0, pageH());
await sleep(900); // let the footer + last lazy images settle
for (let i = 0; i < 20; i++) { // scroll libraries can drift back
  window.scrollTo(0, 0);
  await sleep(100);
  if (i > 5 && window.scrollY === 0) break;
}
await sleep(300); // and let any scroll-linked header return to its rest state

// ------------------------------------------------------------ 5. freeze motion
// Done AFTER the scroll pass so entrance animations have already run to
// completion — otherwise we'd freeze them at their starting (invisible) frame.
const freeze = document.createElement('style');
freeze.setAttribute('data-design-capture', 'freeze');
freeze.textContent = `*, *::before, *::after {
  animation-duration: 1ms !important;
  animation-delay: 0ms !important;
  animation-iteration-count: 1 !important;
  transition-duration: 1ms !important;
  transition-delay: 0ms !important;
  scroll-behavior: auto !important;
  caret-color: transparent !important;
}`;
document.head.appendChild(freeze);
await sleep(250);

// ------------------------------------------------- 6. reveal animation leftovers
// Targeted, not blanket: a blanket `opacity:1` would tear open every modal,
// tooltip and closed dropdown on the page and wreck the shot.
const SKIP = [
  'dialog', '[role="dialog"]', '[role="alertdialog"]', '[role="tooltip"]',
  '[role="menu"]', '[role="listbox"]', '[role="combobox"]', '[aria-modal="true"]',
  '[data-state="closed"]', '[data-headlessui-state]', '[hidden]', '[aria-hidden="true"]',
  '.modal', '.tooltip', '.popover', '.dropdown-menu', '.offcanvas', '.sr-only',
].join(',');

for (const el of document.querySelectorAll('body *')) {
  if (el.closest(SKIP)) continue;
  const cs = getComputedStyle(el);
  // display:none / visibility:hidden are deliberate — leave them alone.
  if (cs.display === 'none' || cs.visibility === 'hidden') continue;
  const r = el.getBoundingClientRect();
  if (r.width < 4 || r.height < 4) continue;
  if (parseFloat(cs.opacity) >= 0.15) continue;
  // Low but non-zero opacity on a textless layer is a deliberate overlay (grain, tint), not a stalled entrance.
  if (parseFloat(cs.opacity) > 0.01 && !el.textContent.trim()) continue;

  // opacity ~0 on a laid-out, sized, non-dialog element after a full scroll
  // pass is an entrance animation that never fired. Reveal it, and undo the
  // paired transform/filter that entrance animations almost always ship with.
  el.style.setProperty('opacity', '1', 'important');
  if (cs.transform && cs.transform !== 'none') el.style.setProperty('transform', 'none', 'important');
  if (cs.filter && cs.filter !== 'none') el.style.setProperty('filter', 'none', 'important');
  if (cs.clipPath && cs.clipPath !== 'none') el.style.setProperty('clip-path', 'none', 'important');
  report.revealed++;
}

// Library-specific: AOS marks un-triggered elements with .aos-init only
for (const el of document.querySelectorAll('[data-aos]')) el.classList.add('aos-animate');
for (const el of document.querySelectorAll('[data-scroll]')) el.classList.add('is-inview');

// ------------------------------------------------- 7. tame fixed-position layers
// In a full-page shot, `position: fixed` elements land wherever the viewport
// was — floating chat bubbles and sticky bottom CTAs end up stamped across
// the middle of the page.
const vh = window.innerHeight;
const vw = window.innerWidth;
for (const el of document.querySelectorAll('body *')) {
  const cs = getComputedStyle(el);
  if (cs.position !== 'fixed') continue;
  const r = el.getBoundingClientRect();
  if (r.width < 2 || r.height < 2) continue;

  if (r.width >= vw * 0.9 && r.height >= vh * 0.9) {
    continue; // full-bleed background / canvas layer — part of the design
  }
  if (r.top <= 40 && r.height < vh * 0.4) {
    el.style.setProperty('position', 'absolute', 'important'); // top nav: render once, in place
    el.style.setProperty('top', `${Math.max(0, Math.round(r.top))}px`, 'important');
    report.fixedPinned++;
  } else if (r.height < vh * 0.6) {
    el.style.setProperty('display', 'none', 'important'); // chat bubble / sticky CTA / back-to-top
    report.fixedHidden++;
  }
}

// Wait out any remaining decoded images
try { await Promise.race([document.fonts.ready, sleep(3000)]); } catch (e) {}
await sleep(500);
