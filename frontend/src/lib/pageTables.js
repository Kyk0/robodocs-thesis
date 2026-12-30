/** Finds a table in the lines of a page and splits it into cells: { text, cols, rows, code }. */

const DIVIDER = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
const GRID = /^\s*\+[-=]{2,}[-=+]*\+\s*$/;
const SIMPLE = /^\s*={2,}(\s+={2,})+\s*$/;
const DIRECTIVE = /^(\s*)\.\. (list-table|csv-table)::\s*(.*)$/;
const OPTION = /^\s*:([\w-]+):(?:\s+(.*)|)$/;
export const indent = (line) => line.length - line.trimStart().length;
export const SKIPPED = new Set(
  "toctree image figure contents meta include literalinclude youtube video highlight redirect-from".split(
    " ",
  ),
);
export const PICTURES = /^\s*(\|[\w-]+\|\s*)+$/;
const CODE_CELL = /^\s*\.\. (?:code-block|code|sourcecode)::.*$/;
const cell = (text, cols = 1, rows = 1) => ({ text: text.trim(), cols, rows });

export function tableAt(lines, i) {
  const line = lines[i];
  let found = null;
  if (DIRECTIVE.test(line)) found = directiveTable(lines, i);
  else if (GRID.test(line)) found = gridTable(lines, i);
  else if (SIMPLE.test(line)) found = simpleTable(lines, i);
  else if (/^\s*<table\b/i.test(line)) found = htmlTable(lines, i);
  else if (line.includes("|") && lines[i + 1]?.includes("-") && DIVIDER.test(lines[i + 1]))
    found = markdownTable(lines, i);
  return found;
}

function markdownTable(lines, i) {
  const head = markdownCells(lines[i]);
  if (head.length !== markdownCells(lines[i + 1]).length) return null;
  const isRow = (line) => /^\s*\|.*\|\s*$/.test(line ?? "") && !PICTURES.test(line);
  let end = i + 2;
  // The index cuts long tables into parts with an empty line between them.
  for (; end < lines.length; end++) {
    if (lines[end].trim() ? lines[end].includes("|") : isRow(lines[end + 1])) {
      if (!lines[end].trim() && DIVIDER.test(lines[end + 2] ?? "") && lines[end + 2].trim()) break;
    } else break;
  }
  const body = lines.slice(i + 2, end).filter((line) => line.trim());
  const rows = body.map((line) => {
    const cells = markdownCells(line).slice(0, head.length);
    while (cells.length < head.length) cells.push(cell(""));
    return cells;
  });
  return { head: head.some((c) => c.text) ? [head] : [], rows, end };
}

function markdownCells(line) {
  const inner = line
    .trim()
    .replace(/^\|/, "")
    .replace(/(?<!\\)\|$/, "");
  return inner
    .split(/(?<!\\)\|/)
    .map((text) => cell(text.replace(/\\\|/g, "|").replace(/<br\s*\/?>/gi, "\n")));
}

function gridTable(lines, i) {
  const base = indent(lines[i]);
  const isBorder = (l) => /\+[-=]{2,}[-=+]*\+/.test(l);
  const isRow = (l) => /^\s*[+|].*[+|]\s*$/.test(l ?? "");
  let end = i;
  for (; end < lines.length; end++) {
    if (isRow(lines[end])) continue;
    const next = lines[end + 1];
    if (lines[end].trim() || !isRow(next) || (GRID.test(lines[end - 1]) && GRID.test(next))) break;
  }
  const area = lines.slice(i, end).filter((l) => l.trim());
  area.forEach((l, n) => (area[n] = l.slice(base).trimEnd()));
  if (area.length < 3) return null;
  const edges = new Set();
  area.filter(isBorder).forEach((l) => [...l].forEach((ch, x) => ch === "+" && edges.add(x)));
  const columns = [...edges].sort((a, b) => a - b);

  const above = [];
  const rows = [];
  let headRows = 0;
  let row = null;
  area.forEach((line, rowNumber) => {
    const border = isBorder(line);
    if (border && rowNumber > 0 && line.includes("=")) headRows = rows.length;
    if (border) row = null;
    if (border && rowNumber === area.length - 1) return;
    if (!border && !row) rows.push((row = []));
    const bars = border ? [] : [...line.matchAll(/\|/g)].map((x) => x.index);
    const edge = bars.length === columns.length ? bars : columns;
    for (let column = 0; column < columns.length - 1;) {
      let to = column + 1;
      if (border) {
        const part = line.slice(columns[column] + 1, columns[to]);
        if (/^[-=]+$/.test(part)) above[column] = null;
        else if (above[column]) {
          above[column].text += `\n${part}`;
          above[column].grows = true;
        }
      } else {
        while (to < columns.length - 1 && line[edge[to]] !== "|") to++;
        const part = line.slice(edge[column] + 1, edge[to]);
        if (!above[column]) {
          above[column] = { text: "", cols: to - column, rows: 1 };
          row.push(above[column]);
        } else if (above[column].grows) above[column].rows += 1;
        above[column].grows = false;
        above[column].text += `\n${part}`;
      }
      column = to;
    }
  });
  const clean = rows.map((r) => r.map((c) => content(c.text, c.cols, c.rows)));
  return { head: clean.slice(0, headRows), rows: clean.slice(headRows), end };
}

function simpleTable(lines, i) {
  const starts = [...lines[i].matchAll(/=+/g)].map((m) => m.index);
  const borders = [i];
  for (let next = i + 1; next < lines.length && borders.length < 3; next++) {
    if (SIMPLE.test(lines[next])) {
      borders.push(next);
      if (!lines[next + 1]?.trim()) break;
    }
  }
  if (borders.length < 2) return null;
  const read = (from, to) => {
    const rows = [];
    for (const line of lines.slice(from + 1, to)) {
      if (!line.trim() || /^[\s-]+$/.test(line)) continue;
      const parts = starts.map((x, k) => line.slice(x, starts[k + 1]).trim());
      if (!parts[0] && rows.length)
        parts.forEach((p, k) => p && (rows.at(-1)[k].text = `${rows.at(-1)[k].text} ${p}`.trim()));
      else rows.push(parts.map((p) => cell(p)));
    }
    return rows;
  };
  const [first, second, third] = borders;
  if (third === undefined) return { head: [], rows: read(first, second), end: second + 1 };
  return { head: read(first, second), rows: read(second, third), end: third + 1 };
}

function directiveTable(lines, i) {
  const [, space, name] = DIRECTIVE.exec(lines[i]);
  let end = i + 1;
  while (end < lines.length && (!lines[end].trim() || indent(lines[end]) > space.length)) end++;
  while (!lines[end - 1].trim()) end--;
  const options = {};
  let from = i + 1;
  for (let m; from < end && (m = OPTION.exec(lines[from])); from++) options[m[1]] = m[2] ?? "";
  const body = lines.slice(from, end);
  if (name === "csv-table") {
    const read = (text) => (text ? [csvCells(text)] : []);
    return { head: read(options.header), rows: body.filter((l) => l.trim()).flatMap(read), end };
  }
  const rows = [];
  let column = null;
  for (const line of body) {
    const start = /^(\s*\* )- ?(.*)$/.exec(line);
    if (start && (column === null || start[1].length === column)) {
      column = start[1].length;
      rows.push([[start[2]]]);
    } else if (column !== null && indent(line) === column && /^\s*-( |$)/.test(line))
      rows.at(-1).push([line.slice(column + 1)]);
    else if (rows.length) rows.at(-1).at(-1).push(line);
  }
  const cells = rows.map((r) => r.map((c) => content(c.join("\n"))));
  const head = Number(options["header-rows"] ?? 0);
  return { head: cells.slice(0, head), rows: cells.slice(head), end };
}

function csvCells(line) {
  const cells = [];
  for (const match of line.matchAll(/\s*(?:"((?:[^"]|"")*)"|([^,]*))\s*(,|$)/g)) {
    cells.push(cell((match[1] ?? match[2]).replace(/""/g, '"')));
    if (!match[3]) break;
  }
  return cells;
}

function htmlTable(lines, i) {
  let end = i;
  while (end < lines.length && !/<\/table>/i.test(lines[end])) end++;
  if (end === lines.length) {
    end = i;
    lines.slice(i).every((line, offset) => {
      if (/^\s*<\/?t|<\/t[dhr]>/i.test(line)) end = i + offset;
      return !line.trim() || /^\s*</.test(line);
    });
  }
  // Only the text is read; nothing of this document is put into the page.
  const html = lines.slice(i, ++end).join("\n");
  const table = new DOMParser().parseFromString(html, "text/html").querySelector("table");
  const all = [...table.querySelectorAll("tr")].map((row) => ({
    head: [...row.children].every((c) => c.tagName === "TH"),
    cells: [...row.children].map((c) => cell(htmlText(c), c.colSpan, c.rowSpan)),
  }));
  const body = all.findIndex((r) => !r.head);
  const cut = body < 0 ? 0 : body;
  for (const row of all.slice(cut))
    if (row.head) row.cells.forEach((c) => (c.text = `**${c.text}**`));
  return {
    head: all.slice(0, cut).map((r) => r.cells),
    rows: all.slice(cut).map((r) => r.cells),
    end,
  };
}

function htmlText(node) {
  const text = node.textContent.replace(/\s+/g, " ").trim();
  return /[<>]/.test(text) && !text.includes("`") ? `\`\`${text}\`\`` : text;
}

function content(text, cols, rows) {
  const lines = text.split("\n").map((l) => l.trimEnd());
  const from = lines.findIndex((l) => l);
  if (!CODE_CELL.test(lines[from] ?? "")) return cell(joined(text), cols, rows);
  let code = lines.slice(from + 1).filter((l, n) => n > 3 || !OPTION.test(l));
  const cut = Math.min(...code.filter((l) => l).map(indent));
  code = code.map((l) => l.slice(cut)).join("\n");
  return { ...cell("", cols, rows), text: code.replace(/^\n+|\n+$/g, ""), code: true };
}

function joined(text) {
  let out = "";
  let gap = false;
  for (let line of text.split("\n").map((l) => l.trim())) {
    const [, name, rest] = /^\.\. ([\w-]+)::\s*(.*)$/.exec(line) ?? [];
    if (SKIPPED.has(name) || /^:[\w-]+:(\s|$)/.test(line)) continue;
    if (name) line = rest;
    if (line === "|") continue;
    if (!line) gap = Boolean(out);
    else {
      out += out && (gap || /^([-*+]|\d+\.) /.test(line)) ? `\n${line}` : `${out && " "}${line}`;
      gap = false;
    }
  }
  return out;
}
