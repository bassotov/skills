// Tags every element that paints something inside the region, and returns its
// box and the CSS that makes it look the way it does. Paint order comes from
// the browser itself (layers.py asks for it over CDP), not from guessing.
//
// Argument: { x, y, w, h } in page coordinates.
(region) => {
  const out = [];
  const near = (c) => /^rgba?\(.*,\s*0(\.0+)?\)$/.test(c) || c === 'transparent';
  // Plain colours, and no invisible shadows.
  const ctx = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const plain = (v) => v.replace(/\b(?:ok)?l(?:ab|ch)\([^()]*\)|\bcolor\([^()]*\)/g, (c) => {
    ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = '#000'; ctx.fillStyle = c; ctx.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
    return a === 255 ? `rgb(${r}, ${g}, ${b})` : `rgba(${r}, ${g}, ${b}, ${+(a / 255).toFixed(2)})`;
  }).replace(/\b3\.35544e\+07px/g, '9999px');
  const shadow = (v) => plain(v).split(/,(?![^(]*\))/).map((x) => x.trim()).filter((x) => !/rgba\([^)]*,\s*0\)|0px 0px 0px 0px/.test(x)).join(', ') || 'none';
  const tilt = (el) => {
    let deg = 0;
    for (let p = el; p; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (s.rotate !== 'none') deg += parseFloat(s.rotate) || 0;
      if (s.transform.startsWith('matrix(')) { const m = new DOMMatrix(s.transform); deg += Math.atan2(m.b, m.a) * 180 / Math.PI; }
    }
    return Math.abs(deg) < 0.2 ? 0 : +deg.toFixed(1);
  };
  const DEFAULTS = {
    'background-image': 'none', 'background-size': 'auto', 'background-position': '0% 0%', 'background-blend-mode': 'normal',
    'border-radius': '0px', 'box-shadow': 'none', 'opacity': '1', 'filter': 'none', 'backdrop-filter': 'none',
    'mix-blend-mode': 'normal', 'mask-image': 'none', 'mask-composite': 'add', 'clip-path': 'none',
    'transform': 'none', 'rotate': 'none', 'scale': 'none', 'perspective': 'none', 'z-index': 'auto',
    'background-clip': 'border-box', 'text-shadow': 'none',
  };
  const name = (el) => {
    const cls = (typeof el.className === 'string' ? el.className : (el.className && el.className.baseVal) || '').trim().split(/\s+/).filter(Boolean).slice(0, 3).join('.');
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : '');
  };
  let id = 0;
  for (const el of document.querySelectorAll('body, body *')) {
    if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue;
    for (const pseudo of ['', '::before', '::after']) {
      const c = getComputedStyle(el, pseudo || null);
      if (pseudo && (c.content === 'none' || c.content === 'normal')) continue;
      if (c.visibility === 'hidden' || c.display === 'none') continue;
      let o = 1;
      for (let p = el; p; p = p.parentElement) o *= parseFloat(getComputedStyle(p).opacity);
      if (o < 0.01) continue;
      const r = el.getBoundingClientRect();
      let box = { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height };
      if (pseudo) {
        // The browser gives no rect for a pseudo-element; absolute ones resolve to px.
        const px = (v) => parseFloat(v) || 0;
        const extra = (a, b) => c.boxSizing === 'border-box' ? 0 : px(c[`padding${a}`]) + px(c[`padding${b}`]) + px(c[`border${a}Width`]) + px(c[`border${b}Width`]);
        const w = px(c.width) + extra('Left', 'Right') || r.width, h = px(c.height) + extra('Top', 'Bottom') || r.height;
        box = c.position === 'absolute' || c.position === 'fixed'
          ? { x: box.x + px(c.left), y: box.y + px(c.top), w, h } : { ...box, w, h };
      }
      if (box.w < 1 || box.h < 1) continue;
      const ix = Math.max(0, Math.min(box.x + box.w, region.x + region.w) - Math.max(box.x, region.x));
      const iy = Math.max(0, Math.min(box.y + box.h, region.y + region.h) - Math.max(box.y, region.y));
      if (ix * iy < 4) continue;

      const tag = el.tagName.toLowerCase();
      const why = [];
      if (!near(c.backgroundColor)) why.push('fill');
      if (/gradient/.test(c.backgroundImage)) why.push('gradient');
      if (/url\(/.test(c.backgroundImage)) why.push('image');
      if (['Top', 'Right', 'Bottom', 'Left'].some((s) => parseFloat(c[`border${s}Width`]) > 0 && c[`border${s}Style`] !== 'none' && !near(c[`border${s}Color`]))) why.push('border');
      if (shadow(c.boxShadow) !== 'none') why.push('shadow');
      if (c.backdropFilter && c.backdropFilter !== 'none') why.push('glass');
      if (!pseudo && /^(img|video|canvas|picture|svg|iframe)$/.test(tag)) why.push(tag);
      let text = '';
      if (pseudo) { const m = c.content.match(/^"(.+)"$/); if (m) text = m[1]; }
      else for (const n of el.childNodes) text += n.nodeType === 3 ? n.textContent : ' ';
      text = text.replace(/\s+/g, ' ').trim();
      if (text) why.push('text');
      if (!why.length) continue;

      const css = {};
      let fontPx = 0;
      for (const [p, d] of Object.entries(DEFAULTS)) {
        const v = p === 'box-shadow' ? shadow(c.boxShadow) : c.getPropertyValue(p);
        if (v && v !== d) css[p] = plain(v).replace(/url\("?data:[^)]{80,}\)/g, 'url(data:…)').slice(0, 600);
      }
      if (!css['background-image']) { delete css['background-size']; delete css['background-position']; }
      if (css['mask-image'] === undefined) delete css['mask-composite'];
      if (!near(c.backgroundColor)) css['background-color'] = plain(c.backgroundColor);
      if (why.includes('border')) css.border = `${c.borderTopWidth} ${c.borderTopStyle} ${plain(c.borderTopColor)}`;
      if (text) {
        css.font = `${c.fontWeight} ${c.fontSize}/${c.lineHeight} ${c.fontFamily.split(',')[0]}`;
        css.color = plain(c.color);
        fontPx = parseFloat(c.fontSize);
        if (c.letterSpacing !== 'normal') css['letter-spacing'] = c.letterSpacing;
      }

      if (!el.hasAttribute('data-dc')) el.setAttribute('data-dc', id++);
      const inside = [];
      for (let p = pseudo ? el : el.parentElement; p; p = p.parentElement) if (p.hasAttribute('data-dc')) inside.push(p.getAttribute('data-dc'));
      out.push({ dc: el.getAttribute('data-dc'), pseudo, inside, el: name(el) + pseudo, why, text: text.slice(0, 80),
        x: Math.round(box.x - region.x), y: Math.round(box.y - region.y), w: Math.round(box.w), h: Math.round(box.h),
        cover: +((ix * iy) / (region.w * region.h)).toFixed(4), opacity: +o.toFixed(3), tilt: tilt(el), fontPx, css });
    }
  }
  return out;
}
