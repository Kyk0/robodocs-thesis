/** Turns a documentation page, Markdown or reStructuredText, into blocks to read. */
import { plain } from "./inlineText.js";
import { indent, PICTURES, SKIPPED, tableAt } from "./pageTables.js";

const FENCE = /^\s*(```|~~~)/;
const HEADING = /^(#{1,6})\s+(.+?)(?:\s+#+)?$/;
const DIRECTIVE = /^\s*\.\. ([\w-]+)::\s*(.*)$/;
const OPTION = /^\s*:[\w-]+:(\s|$)/;
const CODE = new Set(["code-block", "code", "sourcecode", "parsed-literal"]);
const TABS = new Set(["tab-item", "group-tab", "tab"]);
const NOTES = new Set(["note", "warning", "tip", "caution", "important", "attention", "hint"]);
const TARGET = /^\s*\[[^\]]+\]:\s+\S+(\s+"[^"]*")?\s*$/;
const COMMENT = /^\s*(\.\.( |$)(?![\w-]+::)|<!--.*-->\s*$|:::+\s*$|={4,}\s*$|-{4,}\s*$)/;
const NOTICE = /^\s*(?::::+|!!!|\?\?\?\+?|> \[!)\s*(\w+)\]?\s*"?([^"]*)"?\s*$/;
const ITEM = /^(\s*)([-*+]|\d+[.)]|#\.)\s+(\S.*)$/;
const FIELD = /^\s*:(param|parameter|arg|type|returns?|rtype|raises?)\b\s*([^:]*):\s*(.*)$/;
const FIELD_NAMES = { return: "Returns", returns: "Returns", rtype: "Return type" };
const WRAPPED = 50;

export function pageBlocks(text, passage = "", headings = []) {
  const found = passage ? text.indexOf(passage.slice(0, 200)) : -1;
  const from = found < 0 ? Infinity : found;
  const to = found < 0 ? -Infinity : found + passage.length;
  const cuts = [...new Set([0, ...headings.map((h) => h.start), text.length])];
  return cuts.flatMap((start, i) => [
    ...headings
      .filter((h) => h.start === start)
      .map((h) => ({ kind: "heading", text: h.text, used: false, level: h.level })),
    ...sectionBlocks(text.slice(start, cuts[i + 1]), from - start, to - start),
  ]);
}

function sectionBlocks(text, from, to) {
  const blocks = [];
  let open = null;
  let fenced = false;
  let options = false;
  let skipped = -1;
  let styles = false;
  let number = 0;
  let offset = 0;

  const isUsed = (start, end) => start < to && end > from;
  function close() {
    if (open?.lines.some((line) => line.trim())) {
      const used = isUsed(open.start, open.end);
      if (open.kind === "list") blocks.push({ kind: "list", items: listItems(open.lines), used });
      else {
        const text =
          open.kind === "code"
            ? dedent(open.lines).join("\n")
            : paragraph(open.more?.note ? open.lines.map((line) => line.trim()) : open.lines);
        if (open.kind === "code" || plain(text).trim())
          blocks.push({ kind: open.kind, text, used, ...open.more });
      }
    }
    open = null;
  }
  function add(kind, line, start, base = -1) {
    open ??= { kind, base, start, end: start, lines: [] };
    open.lines.push(line);
    open.end = start + line.length;
  }

  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    let line = lines[i];
    const start = offset;
    offset += line.length + 1;
    const blank = !line.trim();
    if (FENCE.test(line)) {
      close();
      fenced = !fenced;
      if (fenced) open = { kind: "code", base: -1, start, end: start, lines: [] };
      continue;
    }
    if (fenced) {
      add("code", line, start);
      continue;
    }
    if (options && OPTION.test(line)) continue;
    options = false;
    if (open?.kind === "code") {
      if (blank || indent(line) > open.base) {
        add("code", line, start);
        continue;
      }
      close();
    }
    if (skipped >= 0 && (blank || indent(line) > skipped)) continue;
    skipped = -1;
    if (styles || /^\s*<(style|script)\b/i.test(line)) {
      styles = !/<\/(style|script)>/i.test(line);
      continue;
    }
    const table = tableAt(lines, i);
    if (table) {
      close();
      while (++i < table.end) offset += lines[i].length + 1;
      i--;
      const { head, rows } = table;
      if ([...head, ...rows].some((row) => row.some((c) => c.text)))
        blocks.push({ kind: "table", head, rows, used: isUsed(start, offset) });
      continue;
    }
    const directive = DIRECTIVE.exec(line);
    if (directive) {
      close();
      options = true;
      const [, name, rest] = directive;
      if (SKIPPED.has(name)) skipped = indent(line);
      if (CODE.has(name)) open = { kind: "code", base: indent(line), start, end: start, lines: [] };
      else if (TABS.has(name) && rest) {
        add("heading", rest, start);
        close();
      } else if (NOTES.has(name)) {
        add("text", `**${named(name)}.** ${rest}`, start);
        open.more = { note: true };
      }
      continue;
    }
    const notice = NOTICE.exec(line);
    if (notice) {
      close();
      add("text", `**${named(notice[1])}.** ${notice[2]}`, start);
      open.more = { note: true };
      continue;
    }
    if (blank && open?.more?.note && open.lines.length === 1) continue;
    if (blank || COMMENT.test(line) || TARGET.test(line) || PICTURES.test(line)) {
      close();
      if (/^\s*\.\./.test(line)) skipped = indent(line);
      continue;
    }
    const heading = HEADING.exec(line);
    if (heading) {
      close();
      add("heading", heading[2], start);
      open.more = { level: heading[1].length };
      close();
      number = 0;
      continue;
    }
    line = line.replace(/^\s*> ?/, "").replace(/^: {3}(?=\S)/, "");
    const field = FIELD.exec(line);
    if (field) {
      const [, name, subject, words] = field;
      const label = subject ? `\`\`${subject}\`\`` : (FIELD_NAMES[name] ?? named(name));
      const kind = subject && name === "type" ? " type:" : /^raise/.test(name) ? " is raised:" : "";
      line = `- ${label}${kind || (subject ? "" : ":")} ${words}`;
    }
    const item = ITEM.exec(line);
    if (item) {
      if (open?.kind !== "list") close();
      const [, space, mark, words] = item;
      add(
        "list",
        `${space}${mark === "#." ? `${++number}.` : mark} ${words.replace(/::$/, ":")}`,
        start,
      );
      if (/::$/.test(words)) {
        close();
        open = { kind: "code", base: indent(line), start: offset, end: offset, lines: [] };
      }
      continue;
    }
    if (/::$/.test(line) && !/^\S*::$/.test(line.trim())) {
      add("text", line.replace(/::$/, ":"), start);
      close();
      open = { kind: "code", base: indent(line), start: offset, end: offset, lines: [] };
      continue;
    }
    add("text", line, start);
  }
  close();
  return blocks;
}

const named = (word) => word[0].toUpperCase() + word.slice(1).toLowerCase();

function paragraph(lines) {
  let out = "";
  let last = "";
  for (const line of dedent(lines.map((l) => l.trimEnd()))) {
    const goesOn = last.length >= WRAPPED || /^\*\*\w+\.\*\*\s*$/.test(last);
    out += !out ? line : goesOn && !/^\s*\|/.test(line) ? ` ${line.trim()}` : `\n${line}`;
    last = line;
  }
  return out;
}

function listItems(lines) {
  const items = [];
  const open = [];
  for (const line of lines) {
    const [, space, mark, words] = ITEM.exec(line) ?? [];
    if (mark === undefined) {
      items.at(-1).text += ` ${line.trim()}`;
      continue;
    }
    while (open.length && open.at(-1) > space.length) open.pop();
    if (open.at(-1) !== space.length) open.push(space.length);
    items.push({ mark: /^\d/.test(mark) ? mark : "", depth: open.length - 1, text: words });
  }
  return items;
}

function dedent(lines) {
  const out = [...lines];
  while (out.length && !out[0].trim()) out.shift();
  while (out.length && !out.at(-1).trim()) out.pop();
  const cut = Math.min(...out.filter((l) => l.trim()).map(indent));
  return out.map((l) => l.slice(cut));
}
