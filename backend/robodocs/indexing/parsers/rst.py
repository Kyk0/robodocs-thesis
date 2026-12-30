"""Split an RST page into sections, and pack each section into chunks."""

import re

ADORN = set("=-~^\"'*+#<>_:.`")


def is_adornment(line):
    s = line.rstrip()
    return len(s) >= 3 and s[0] in ADORN and s == s[0] * len(s)


def slug(title):
    return re.sub(r"^[^a-z]+", "", re.sub(r"[^a-z0-9]+", "-", title.lower())).strip("-")


def find_sections(lines):
    styles = []
    path = []
    sections, body = [], []
    i, n = 0, len(lines)
    while i < n:
        title, style, used = None, None, 0
        if (
            is_adornment(lines[i])
            and i + 2 < n
            and lines[i + 1].strip()
            and lines[i + 2].rstrip() == lines[i].rstrip()
        ):
            title, style, used = lines[i + 1].strip(), ("over", lines[i][0]), 3
        elif (
            lines[i].strip()
            and not lines[i][0].isspace()
            and i + 1 < n
            and is_adornment(lines[i + 1])
            and len(lines[i + 1].rstrip()) >= len(lines[i].rstrip())
        ):
            title, style, used = lines[i].strip(), ("under", lines[i + 1][0]), 2
        if title is None:
            body.append(lines[i])
            i += 1
            continue
        sections.append((list(path), body))
        body = []
        if style not in styles:
            styles.append(style)
        level = styles.index(style)
        path = path[:level] + [title]
        i += used
    sections.append((list(path), body))
    return sections


def to_blocks(body):
    paras, cur = [], []
    for line in body + [""]:
        if line.strip():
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


def cut_huge(block, hard_max):
    parts, cur = [], ""
    for line in block.split("\n"):
        if cur and len(cur) + len(line) + 1 > hard_max:
            parts.append(cur)
            cur = ""
        cur = cur + "\n" + line if cur else line
    return parts + [cur] if cur else parts


def has_code(block):
    return (
        block[:1].isspace()
        or re.search(
            r"(?m)^[ \t]*(?:`{3,}|~{3,}|\.\. (?:code|code-block|sourcecode)::)|::[ \t]*$", block
        )
        is not None
    )


def pack(blocks, max_chars, hard_max, overlap=0):
    pieces = []
    for b in blocks:
        pieces += cut_huge(b, hard_max) if len(b) > hard_max and not has_code(b) else [b]
    chunks, cur = [], []
    for b in pieces:
        if cur and len("\n\n".join(cur)) + len(b) + 2 > max_chars:
            chunks.append("\n\n".join(cur))
            carry = cur[-overlap:] if overlap else []
            cur = carry if carry and len("\n\n".join(carry)) < max_chars // 2 else []
        cur.append(b)
    if cur:
        chunks.append("\n\n".join(cur))
    return chunks


def chunk_file(text, max_chars, hard_max, min_chars, overlap=0):
    lines = [l for l in text.splitlines() if not re.match(r"^\.\. _[^:]+:\s*$", l)]
    out = []
    for path, body in find_sections(lines):
        for part in pack(to_blocks(body), max_chars, hard_max, overlap):
            if len(part.strip()) >= min_chars:
                out.append({"headings": path, "text": part.strip()})
    return out


def _cells(line, bounds):
    pipes = [i for i, ch in enumerate(line) if ch == "|"]
    out = {}
    for a, b in zip(pipes, pipes[1:]):
        text = line[a + 1 : b].strip()
        cols = [i for i in range(len(bounds) - 1) if bounds[i] >= a - 1 and bounds[i + 1] <= b + 1]
        for c in cols:
            out[c] = text
    return out


def _grid_table_to_sentences(lines):
    border = next((l for l in lines if l.startswith("+=")), lines[0])
    bounds = [i for i, ch in enumerate(border) if ch == "+"]
    ncol = len(bounds) - 1
    header, rows, cur, in_header = [""] * ncol, [], None, any(l.startswith("+=") for l in lines)
    for line in lines:
        if line.startswith("+"):
            if cur is not None:
                if in_header:
                    header = [(h + " " + c).strip() for h, c in zip(header, cur)]
                else:
                    rows.append(cur)
            cur = None
            if line.startswith("+="):
                in_header = False
            continue
        cur = cur or [""] * ncol
        for c, text in _cells(line, bounds).items():
            cur[c] = (cur[c] + " " + text).strip()
    sentences = []
    for r in rows:
        values = [v for v in r if v]
        if len(set(values)) == 1 and r.count(values[0]) > 1:
            sentences.append(values[0].strip("*") + ":")
            continue
        label = f"{header[0]} {r[0]}".strip()
        pairs = [
            f"{h or f'column {i}'}: {v}" for i, (h, v) in enumerate(zip(header, r)) if i > 0 and v
        ]
        sentences.append(f"{label}: " + "; ".join(pairs) + ".")
    return sentences


def tables_to_sentences(text):
    out, block = [], []
    for line in text.splitlines() + [""]:
        if line.startswith(("+", "|")):
            block.append(line.rstrip())
            continue
        if block:
            out += _grid_table_to_sentences(block) if block[0].startswith("+") else block
            block = []
        out.append(line)
    return "\n".join(out)
