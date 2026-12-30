/** Splits a line of documentation text into plain words, code, links and emphasis. */

const INLINE = new RegExp(
  [
    /``(?<code>.+?)``/,
    /:[\w:+-]+:`(?<role>[^`]+)`/,
    /`(?<named>[^`<\n]+?)\s*<(?<target>[^>`]+)>`__?/,
    /`(?<ticks>[^`\n]+)`(?<reference>__?)?/,
    /!\[[^\]\n]*\](?:\([^)\n]*\)|\[[^\]\n]*\])/,
    /\[(?<label>(?:!\[[^\]\n]*\]\([^)\n]*\)|[^[\]\n])*)\](?:\((?<href>[^)\s]*)[^)\n]*\)|\[[^\]\n]*\])/,
    /<a\s[^>]*?href="(?<anchor>[^"]*)"[^>]*>(?<words>[^<]*)<\/a>/,
    /<\/?(?!https?:)[a-zA-Z][^>\n]*>/,
    /<?(?<url>https?:\/\/[^\s<>()[\]"'`|]*[^\s<>()[\]"'`|.,;:*])>?/,
    /\*\*(?<bold>[^*\n]+)\*\*/,
    /(?<![\w*])\*(?<italic>[^\s*](?:[^*\n]*[^\s*])?)\*(?![\w*])/,
    /(?<![\w/])_(?<emphasis>[^\s_](?:[^_\n]*[^\s_])?)_(?![\w/])/,
    /:(?:fa|material|octicons|fontawesome)-[\w -]*:/,
  ]
    .map((pattern) => pattern.source)
    .join("|"),
  "gs",
);

export function inlineParts(text) {
  const parts = [];
  const add = (kind, value, more) => value && parts.push({ kind, text: value, ...more });
  const link = (words, href) =>
    /^https?:\/\//.test(href ?? "") ? add("link", words, { href }) : add("text", words);
  const clean = text.replace(ATTRIBUTES, "");
  let last = 0;
  for (const match of clean.matchAll(INLINE)) {
    const groups = match.groups;
    add("text", plain(clean.slice(last, match.index)));
    last = match.index + match[0].length;
    if (groups.code) add("code", groups.code);
    else if (groups.role) role(match[0], groups.role, add);
    else if (groups.named) link(groups.named, groups.target);
    else if (groups.ticks) add(groups.reference ? "text" : "code", groups.ticks);
    else if (groups.label) {
      const code = /^`([^`]+)`$/.exec(groups.label);
      if (code && !/^https?:/.test(groups.href ?? "")) add("code", code[1]);
      else link(plain(groups.label).replace(/[`*]/g, ""), groups.href);
    } else if (groups.words) link(plain(groups.words), groups.anchor);
    else if (groups.url) link(groups.url, groups.url);
    else if (groups.bold)
      for (const part of inlineParts(groups.bold))
        parts.push(part.kind === "text" ? { ...part, kind: "bold" } : { ...part, strong: true });
    else if (groups.italic || groups.emphasis)
      add("italic", plain(groups.italic ?? groups.emphasis).replace(/`/g, ""));
  }
  add("text", plain(clean.slice(last)));
  return parts;
}

const MARKS = { "\\blacksquare": "■", "\\square": "□" };

function role(whole, content, add) {
  const named = /^(.*?)\s*<[^>]+>$/s.exec(content);
  if (/^:icon:/.test(whole)) return;
  if (/^:math:/.test(whole) && MARKS[content]) return add("text", MARKS[content]);
  if (/^:(doc|ref|term|abbr)/.test(whole)) add("text", (named?.[1] ?? content).trim());
  else add("code", (named?.[1] ?? content).replace(/^~(?:.*\.)?/, ""));
}

const ATTRIBUTES =
  /(?<=[)\]])\{:?\s*(?:[#.][\w-]+|[\w-]+=(?:"[^"]*"|'[^']*'|[^\s}"']+))(?:\s+(?:[#.][\w-]+|[\w-]+=(?:"[^"]*"|'[^']*'|[^\s}"']+)))*\s*\}/g;

const ENTITIES = { nbsp: " ", lt: "<", gt: ">", quot: '"', amp: "&", "#39": "'" };

export function plain(text) {
  return text
    .replace(ATTRIBUTES, "")
    .replace(/\[\]\([^)\n]*\)/g, (all, at, whole) => (whole[at - 1] === "!" ? all : ""))
    .replace(/\|(_\w*|br|hr)\|/g, "")
    .replace(/(?<![\w|])\|([A-Za-z][\w-]{2,})\|(?![\w|])/g, "$1")
    .replace(/(?<![\w*])\*([^\s*](?:[^*\n]*[^\s*])?)\*(?![\w*])/g, "$1")
    .replace(/(?<![\w/])_([^\s_](?:[^_\n]*[^\s_])?)_(?![\w/])/g, "$1")
    .replace(/:(?:fa|material|octicons|fontawesome)-[\w -]*:\s*/g, "")
    .replace(/<!--.*?-->/gs, "")
    .replace(/<\/?(iframe|img|video|source|div|a|p|span|details|summary)\b[^>]*>/gi, "")
    .replace(/<\/?[a-zA-Z][^>\n]*>/g, "")
    .replace(/!\[[^\]\n]*\](\([^)\n]+\)|\[[^\]\n]*\])/g, "")
    .replace(/\[([^\]\n]+)\](\([^)\n]+\)|\[[^\]\n]*\])/g, "$1")
    .replace(/&(nbsp|lt|gt|quot|amp|#39);/g, (_, name) => ENTITIES[name]);
}
