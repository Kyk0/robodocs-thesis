"""Markdown documentation (MkDocs, MyST, Hugging Face, Webots, Doxygen pages) as chunks."""

import re
import unicodedata

import yaml

from robodocs.indexing.parsers.rst import pack, slug

HTML_COMMENT = re.compile(r"<!--.*?-->")

DOXYGEN_PAGE = re.compile(r"^\\page\s+\S+\s*(.*?)\s*$")

WEBOTS_LABEL = re.compile(r'^(\s*)%(?:tab|figure|spoiler)\s+"([^"]*)"\s*$')

WEBOTS_DROP = re.compile(r"^\s*%(?:tab-component\b|tab-end\b|end\b|figure\s*$)")

WEBOTS_CHART = re.compile(r"^\s*%chart\s*$")

FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
ANCHOR = re.compile(r"\s*\{\s*#([\w-]+)[^}]*\}\s*$")
ADMONITION = re.compile(r'^(\s*)(?:!!!|\?\?\?\+?)\s+(\w+)(?:\s+"([^"]*)")?\s*$')
TAB = re.compile(r'^(\s*)===\s+"([^"]*)"\s*$')
MACRO_LINE = re.compile(r"^\s*(\{\{.*\}\}|\{%.*%\})\s*$")
MACRO = re.compile(r"\{\{.*?\}\}|\{%.*?%\}")
MYST_BLOCK = re.compile(r"^(\s*):::+\s*(?:\{([\w-]+)\}\s*(.*?))?\s*$")
MYST_ROLE = re.compile(r"(?<![\w$`])\{[\w-]+\}(?=`)")
DROP_LINE = re.compile(
    r"^\s*(\{[.#][^}]*\}|</?(div|figure|figcaption|center|details|summary|span|p|br)\b[^>]*>)\s*$"
)


def md_slug(title):
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    t = re.sub(r"[^\w\s-]", "", t).strip().lower()
    return re.sub(r"[-\s]+", "-", t)


def sphinx_md_slug(title):
    return slug(title.replace("'", ""))


def hf_slug(title):
    return re.sub(r"[^\w-]", "", re.sub(r"[\s`]", "-", title.lower()))


HF_OPEN = re.compile(r"^\s*<(Tip|hfoption)\b([^>]*)>\s*$")
HF_DROP = re.compile(r"^\s*</?(Tip|hfoptions|hfoption)\b[^>]*>\s*$")


def clean_lines(text, variables):
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i, l in enumerate(lines[1:], 1) if l.strip() == "---"), 0)
        lines = lines[end + 1 :]
    out, in_code, in_chart = [], False, False
    for line in lines:
        for name, value in variables.items():
            line = re.sub(r"\{\{\s*" + re.escape(name) + r"\s*\}\}", value, line)
        if in_chart:
            in_chart = not WEBOTS_DROP.match(line)
            continue
        if FENCE.match(line):
            in_code = not in_code
        elif not in_code:
            if MACRO_LINE.match(line) or DROP_LINE.match(line) or WEBOTS_DROP.match(line):
                continue
            if WEBOTS_CHART.match(line):
                in_chart = True
                continue
            line = HTML_COMMENT.sub("", line).rstrip() if "<!--" in line else line
            page = DOXYGEN_PAGE.match(line)
            if page:
                if not page.group(1):
                    continue
                line = f"# {page.group(1)}"
            webots = WEBOTS_LABEL.match(line)
            if webots:
                line = f"{webots.group(1)}{webots.group(2)}:"
            line = MYST_ROLE.sub("", MACRO.sub("", line))
            hf = HF_OPEN.match(line)
            if hf:
                opt = re.search(r'id="([^"]*)"', hf.group(2))
                line = (opt.group(1) if opt else hf.group(1)) + ":"
            elif HF_DROP.match(line):
                continue
            adm, tab, myst = ADMONITION.match(line), TAB.match(line), MYST_BLOCK.match(line)
            if adm:
                indent, kind, title = adm.groups()
                line = f"{indent}{kind.capitalize()}" + (f": {title}" if title else "") + ":"
            elif tab:
                line = f"{tab.group(1)}{tab.group(2)}:"
            elif myst:
                indent, kind, title = myst.groups()
                if not kind:
                    continue
                line = f"{indent}{kind.capitalize()}" + (f": {title}" if title else "") + ":"
        out.append(line)
    return out


def find_sections(lines, slugger=md_slug):
    sections, path, anchor, body, in_code = [], [], "", [], False
    for line in lines:
        m = None if in_code else HEADING.match(line)
        if FENCE.match(line):
            in_code = not in_code
        if not m:
            body.append(line)
            continue
        sections.append((list(path), anchor, body))
        body = []
        level, title = len(m.group(1)), m.group(2)
        a = ANCHOR.search(title)
        title = ANCHOR.sub("", title).strip()
        anchor = a.group(1) if a else slugger(title)
        title = re.sub(r"[*`]", "", title)
        path = path[: level - 1] + [title]
    sections.append((list(path), anchor, body))
    return sections


def to_blocks(body):
    paras, cur, in_code = [], [], False
    for line in body + [""]:
        if FENCE.match(line):
            in_code = not in_code
        if line.strip() or in_code:
            cur.append(line)
        elif cur:
            paras.append(cur)
            cur = []
    blocks = []
    for p in paras:
        if blocks and p[0][:1].isspace():
            blocks[-1] = blocks[-1] + [""] + p
        else:
            blocks.append(p)
    return ["\n".join(b) for b in blocks]


def chunk_markdown(
    text, max_chars, hard_max, min_chars, variables=None, slugger=md_slug, overlap=0
):
    out = []
    for path, anchor, body in find_sections(clean_lines(text, variables or {}), slugger):
        for part in pack(to_blocks(body), max_chars, hard_max, overlap):
            if len(part.strip()) >= min_chars:
                out.append({"headings": path, "anchor": anchor, "text": part.strip()})
    return out


def nav_pages(root, nav_file):
    root = root.resolve()

    class Loader(yaml.SafeLoader):
        pass

    def include(loader, node):
        path = (root / node.value).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"!include outside the repo: {node.value}")
        return yaml.load(path.read_text(), Loader)

    Loader.add_constructor("!include", include)
    release_dir = (root / nav_file).parent

    def walk(items):
        for item in items:
            if isinstance(item, list):
                yield from walk(item)
                continue
            if "file" in item:
                f = item["file"]
                yield (
                    item["name"],
                    (
                        root / "common" / f[len("common:") :]
                        if f.startswith("common:")
                        else release_dir / f
                    ),
                )
            yield from walk(item.get("children") or [])

    return list(walk(yaml.load((root / nav_file).read_text(), Loader)["pages"]))
