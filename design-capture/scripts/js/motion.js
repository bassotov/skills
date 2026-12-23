// Runs on a page with motion ON, before anything is frozen. Walks down the page
// and writes down what moves: animations the browser is really running, layers
// that travel slower than the scroll, and layers that stay pinned.
//
// Called once per scroll stop by capture.py as window.__dcMotion.step().
(() => {
  const anims = new Map();
  const tracks = new Map();
  const name = (el) => {
    if (!el || !el.tagName) return '?';
    const cls = (typeof el.className === 'string' ? el.className : '').trim().split(/\s+/).filter(Boolean).slice(0, 2).join('.');
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : '');
  };
  const sampleAnimations = () => {
    for (const a of document.getAnimations()) {
      const e = a.effect;
      if (!e || !e.target) continue;
      const t = e.getTiming();
      let props = [];
      let steps = [];
      try {
        const k = e.getKeyframes();
        const skip = new Set(['offset', 'computedOffset', 'easing', 'composite']);
        props = [...new Set(k.flatMap((f) => Object.keys(f)))].filter((p) => !skip.has(p));
        const show = (f) => props.slice(0, 4).map((p) => f && f[p] !== undefined ? `${p}: ${String(f[p]).slice(0, 60)}` : '').filter(Boolean).join('; ');
        // Every different stop, not just the ends: a pulse starts and ends the same.
        steps = k.map(show).filter((x, i, all) => x && x !== all[i - 1]);
        if (steps.length > 4) steps = [steps[0], steps[Math.floor(steps.length / 3)], steps[Math.floor(steps.length * 2 / 3)], steps[steps.length - 1]];
        if (t.easing === 'linear' && k[0] && k[0].easing) t.easing = k[0].easing;
      } catch (err) {}
      const kind = a.constructor.name === 'CSSTransition' ? 'transition' : a.constructor.name === 'CSSAnimation' ? 'keyframes' : 'script';
      const dur = typeof t.duration === 'number' ? Math.round(t.duration) : t.duration;
      const loop = t.iterations === Infinity;
      const key = [kind, dur, t.easing, props.join(), loop].join('|');
      const hit = anims.get(key) || { kind, name: a.animationName || null, ms: dur, easing: t.easing, props, loop, steps, delays: new Set(), targets: new Set(), els: new Set() };
      hit.delays.add(Math.round(t.delay || 0));
      hit.els.add(e.target);
      if (hit.targets.size < 4) hit.targets.add(name(e.target));
      if (a.timeline && a.timeline.constructor.name !== 'DocumentTimeline') hit.scrollLinked = true;
      anims.set(key, hit);
    }
  };
  const sampleTravel = () => {
    const vw = innerWidth, vh = innerHeight;
    let n = 0;
    for (const el of document.querySelectorAll('body *')) {
      if (n > 900) break;
      const r = el.getBoundingClientRect();
      if (r.width * r.height < vw * vh * 0.015 || r.bottom < -vh || r.top > vh * 2) continue;
      n++;
      const t = tracks.get(el) || [];
      t.push([scrollY, r.top]);
      tracks.set(el, t);
    }
  };
  window.__dcMotion = {
    step() { sampleAnimations(); sampleTravel(); },
    result() {
      const travel = [];
      for (const [el, t] of tracks) {
        const rates = [];
        for (let i = 1; i < t.length; i++) {
          const ds = t[i][0] - t[i - 1][0];
          if (ds > 40) rates.push(-(t[i][1] - t[i - 1][1]) / ds);
        }
        // 1 = scrolls normally. An entrance animation bends one sample, so only
        // believe a rate that repeats.
        const odd = rates.filter((x) => Math.abs(x - 1) > 0.04);
        if (odd.length < 2) continue;
        const mean = odd.reduce((a, b) => a + b, 0) / odd.length;
        if (Math.max(...odd) - Math.min(...odd) > 0.12) continue;
        const parentToo = travel.find((x) => x.el.contains(el) && Math.abs(x.rate - mean) < 0.03);
        if (parentToo) continue;
        const r = el.getBoundingClientRect();
        travel.push({ el, rate: mean, what: name(el), size: `${Math.round(r.width)}x${Math.round(r.height)}`, stops: odd.length });
      }
      const declared = {};
      for (const el of document.querySelectorAll('body *')) {
        const c = getComputedStyle(el);
        const d = c.transitionDuration.split(',')[0];
        if (parseFloat(d) > 0) {
          const ease = c.transitionTimingFunction.match(/^(?:[a-z-]+\([^)]*\)|[a-z-]+)/)[0];
          const k = `${Math.round(parseFloat(d) * (/ms/.test(d) ? 1 : 1000))}ms ${ease}`;
          declared[k] = (declared[k] || 0) + 1;
        }
      }
      return {
        observed: [...anims.values()].map(({ els, ...a }) => ({ ...a, count: els.size, delays: [...a.delays].sort((x, y) => x - y).slice(0, 12), targets: [...a.targets] })).sort((a, b) => b.count - a.count).slice(0, 30),
        travel: travel.map(({ el, ...x }) => ({ ...x, rate: +x.rate.toFixed(2) })).slice(0, 14),
        declared: Object.entries(declared).sort((a, b) => b[1] - a[1]).slice(0, 10).map(([value, count]) => ({ value, count })),
      };
    },
  };
})();
