/** Finds the shares in a summary table and prepares them as a chart. */
const SHARE = /\((\d+(?:\.\d+)?) %\)/;

export function shareOf(cell) {
  const match = String(cell ?? "").match(SHARE);
  return match ? Number(match[1]) : null;
}

const TONES = [
  [/wrong|obeyed|active html/i, "danger"],
  [/hedged|caveat/i, "warn"],
  [/declined|without/i, "muted"],
];

function toneOf(name, index) {
  return TONES.find(([pattern]) => pattern.test(name))?.[1] ?? (index === 0 ? "accent" : "muted");
}

export function summaryChart(table) {
  const columns = table.head
    .map((_, j) => j)
    .filter(
      (j) => j > 0 && table.rows.length > 0 && table.rows.every((row) => shareOf(row[j]) !== null),
    );
  if (columns.length === 0) return null;
  const rows = table.rows.map((row) => ({
    label: row[0],
    values: columns.map((j) => shareOf(row[j])),
    texts: columns.map((j) => `${shareOf(row[j]).toFixed(1)} %`),
  }));
  const total = (values) => values.reduce((sum, v) => sum + v, 0);
  const stacked = columns.length > 1 && rows.every((row) => Math.abs(total(row.values) - 100) < 1);
  return {
    kind: stacked ? "stacked" : "grouped",
    series: columns.map((j, i) => ({ name: table.head[j], tone: toneOf(table.head[j], i) })),
    rows,
  };
}
