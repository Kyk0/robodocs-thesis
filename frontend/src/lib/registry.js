/** Turns a row of the run registry into readable cells. */
const HELPER = /_(k|n|lo|hi)$/;
const SUPERSEDED = /abstained_(fixed|broad)/;

export const IDENTITY = [
  "bundle",
  "date",
  "model",
  "config",
  "split",
  "prompt",
  "commit",
  "check_version",
  "host",
  "index_content_id",
  "index_chunks",
  "thinking",
  "temperature",
  "max_tokens",
];

const percent = (value) => `${(100 * value).toFixed(1)} %`;
const plain = (value) =>
  Math.abs(+value) >= 100 ? String(Math.round(+value)) : String(+(+value).toPrecision(3));

export function metricText(key, value, row) {
  if (value === "" || value == null) return "–";
  if (Number.isNaN(+value)) return value;
  const isRate = `${key}_k` in row;
  const show = isRate ? percent : plain;
  const interval =
    `${key}_lo` in row ? ` [${show(row[`${key}_lo`])}–${show(row[`${key}_hi`])}]` : "";
  const counts = isRate
    ? ` (${row[`${key}_k`]}/${row[`${key}_n`]})`
    : `${key}_n` in row
      ? ` n=${row[`${key}_n`]}`
      : "";
  return show(value) + interval + counts;
}

export function metricCells(row) {
  return Object.keys(row)
    .filter((key) => !(HELPER.test(key) && key.replace(HELPER, "") in row) && !SUPERSEDED.test(key))
    .map((key) => [key, metricText(key, row[key], row)]);
}

export const runName = (run) => run.model.replace(/^qwen/, "Qwen").replace(/-(\d+)b$/, " $1B");
