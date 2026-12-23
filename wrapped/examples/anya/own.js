/** Twenty milk teeth in a smile. The lost ones leave a gap and lie below, in colour. `lost`: 0-9 above, 10-19 below, from the left. */
pictures.teeth = (t, box) => {
  const WIDTHS = [27, 26, 22, 23, 28];
  const row = [...WIDTHS, ...[...WIDTHS].reverse()];
  const tooth = (w, h, up) => {
    const r = w * 0.42;
    // The biting edge is flat, the gum side round.
    const d = `M${-w / 2 + 3} ${h / 2}Q${-w / 2} ${h / 2} ${-w / 2} ${h / 2 - 3}L${-w / 2 + 1.5} ${-h / 2 + r}Q${-w / 2 + 2} ${-h / 2} 0 ${-h / 2}Q${w / 2 - 2} ${-h / 2} ${w / 2 - 1.5} ${-h / 2 + r}L${w / 2} ${h / 2 - 3}Q${w / 2} ${h / 2} ${w / 2 - 3} ${h / 2}z`;
    return up ? d : d.replace(/(-?[\d.]+) (-?[\d.]+)/g, (_, x, y) => `${x} ${round(-y)}`);
  };
  const places = [0, 1].flatMap((jaw) => {
    const size = jaw ? 0.88 : 1;
    let x = 137 - (row.reduce((a, b) => a + b, 0) * size + 9 * 2) / 2;
    return row.map((wide) => {
      const w = wide * size;
      const at = x + w / 2;
      x += w + 2;
      const u = (at - 137) / 137;
      const h = (jaw ? 25 : 31) - Math.abs(u) * 5;
      return { w, h, up: !jaw, x: round(at), y: round((jaw ? 63 : 32) - u * u * 15), turn: round(-u * 13) };
    });
  });
  const lost = new Set(t.lost);
  const spot = ({ x, y, turn }) => `translate(${x} ${y}) rotate(${turn})`;
  const kept = places.map((p, i) => `<path class="${lost.has(i) ? "gap" : "tooth"}" transform="${spot(p)}" d="${tooth(p.w, p.h, p.up)}"/>`);
  const down = t.lost.map((i, n) => ({ ...places[i], from: places[i], x: 137 + (n - (t.lost.length - 1) / 2) * 36, y: 112, turn: [-14, 9, -5, 16, -10][n % 5] }));
  box.innerHTML = `<svg class="teeth" viewBox="0 0 274 130">${kept.join("")}${down.map((p) => `<path class="accent" transform="${spot(p)}" d="${tooth(p.w, p.h, p.up)}"/>`).join("")}</svg>`;
  if (still) return;
  const css = ({ x, y, turn }) => `translate(${x}px, ${y}px) rotate(${turn}deg)`;
  const fallen = [...box.querySelectorAll(".accent")];
  box.addEventListener("pointerenter", () => {
    if (fallen.some((node) => node.getAnimations().length)) return;
    fallen.forEach((node, n) =>
      node.animate({ transform: [css(down[n].from), css(down[n])] }, { duration: 650, delay: n * 110, fill: "backwards", easing: "cubic-bezier(0.5, 0, 0.7, 1.25)" }),
    );
  });
};

/** Adjarian ones from above: a boat of dough with a knot at each end, cheese, and the egg in colour. */
pictures.khachapuri = (t, box) => {
  const ACROSS = 10;
  const [W, H] = [27.4, 45];
  const all = (draw) => range(t.number, (i) => draw(((i % ACROSS) + 0.5) * W, (Math.floor(i / ACROSS) + 0.5) * H)).join("");
  const lens = (w, h) => (x, y) => `M${round(x)} ${round(y - h)}C${round(x + w)} ${round(y - h * 0.45)} ${round(x + w)} ${round(y + h * 0.45)} ${round(x)} ${round(y + h)}C${round(x - w)} ${round(y + h * 0.45)} ${round(x - w)} ${round(y - h * 0.45)} ${round(x)} ${round(y - h)}z`;
  const ball = (r, dy) => (x, y) => `M${round(x - r)} ${round(y + dy)}a${r} ${r} 0 1 1 ${2 * r} 0a${r} ${r} 0 1 1 ${-2 * r} 0z`;
  box.innerHTML = `<svg viewBox="0 0 ${ACROSS * W} ${Math.ceil(t.number / ACROSS) * H}"><path class="ink" d="${all(lens(14.5, 18))}${all(ball(3.2, -17))}${all(ball(3.2, 17))}"/><path class="cheese" d="${all(lens(9, 11.5))}"/><path class="accent" d="${all(ball(3.6, 0))}"/></svg>`;
};
