/** Round axis values and number formats of the charts. */

export function niceTicks(min, max) {
  const raw = (max - min) / 4;
  const mag = 10 ** Math.floor(Math.log10(raw || 1));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((v) => v >= raw) ?? raw;
  const out = [];
  for (let tick = Math.ceil(min / step) * step; tick <= max + step / 1e6; tick += step)
    out.push(Math.round(tick / step) * step);
  return out;
}

export function niceMax(value) {
  if (value <= 0) return 1;
  const mag = 10 ** Math.floor(Math.log10(value));
  return (
    [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].map((m) => m * mag).find((v) => v >= value * 1.1) ??
    value
  );
}

export const pct = (v) => `${(v * 100).toFixed(1).replace(/\.0$/, "")}%`;
export const pctTick = (v) => `${Math.round(v * 100)}%`;
