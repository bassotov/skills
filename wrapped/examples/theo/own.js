/** A plant for every month, with a pair of leaves for each kilo. The best month is in colour. */
pictures.garden = (t, box) => {
  const most = Math.max(...t.months);
  const best = t.months.indexOf(most);
  const LEAF = "c1 -4 5 -6 9 -6c0 4 -3 7 -9 6z";
  const root = el(
    "div",
    "columns garden",
    t.months
      .map((kilos, m) => {
        const high = 10 + kilos * 6.4;
        const leaves = range(kilos, (i) => {
          const y = high - 9 - i * 6.4;
          return `<path d="M0 ${y}${LEAF}"/><path transform="scale(-1 1)" d="M0 ${y}${LEAF}"/>`;
        });
        return `<div data-m="${m}"><svg class="mark" viewBox="-10 0 20 ${high}"><g class="pile" style="animation-delay:${m * 45}ms"><path class="stem" d="M0 ${high}V${kilos ? 3 : high - 5}"/>${leaves.join("")}</g></svg>${monthLabel(m)}</div>`;
      })
      .join(""),
  );
  box.classList.add("fits");
  box.append(root);
  const draw = (at) =>
    [...root.children].forEach((plant, m) => {
      plant.classList.toggle("best", m === (at ?? best));
      plant.classList.toggle("current", m === at);
      plant.querySelector(".mark").classList.toggle("faded", at !== null && m !== at);
    });
  draw(null);
  return monthly(t, t.months, { locate: monthAt(root), draw });
};
