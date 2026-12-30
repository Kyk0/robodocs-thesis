"""MuJoCo documentation: clean its RST directives and chunk the API pages."""

import re

from robodocs.indexing.parsers.rst import (
    cut_huge,
    find_sections,
    is_adornment,
    pack,
    slug,
    to_blocks,
)

OMIT = re.compile(r"^(\s*)\.\. (raw|image|youtube|toctree|bibliography|cssclass)::")
ROLE = re.compile(r":(?:ref|doc|at|el|st|co|pr|su|class|func|mod|math):`([^`]+)`")


def prepare_mujoco(text):
    lines, out, i = text.splitlines(), [], 0
    code_indent = None
    while i < len(lines):
        line = lines[i]
        indent = len(line) - len(line.lstrip())
        if code_indent is not None:
            if not line.strip() or indent > code_indent:
                out.append(line)
                i += 1
                continue
            code_indent = None
        if (
            re.match(r"^\s*\.\. code(?:-block)?::", line)
            or line.rstrip().endswith("::")
            and not line.lstrip().startswith(".. ")
        ):
            code_indent = indent
        if OMIT.match(line):
            i += 1
            while i < len(lines) and (
                not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent
            ):
                i += 1
            continue

        def visible(match):
            value = match[1]
            return value.split("<", 1)[0].strip() if "<" in value else value

        out.append(ROLE.sub(visible, line))
        i += 1
    return "\n".join(out)


def heading_targets(text):
    lines, targets, pending = text.splitlines(), {}, None
    for i, line in enumerate(lines):
        target = re.match(r"^\.\. _([^:]+):\s*$", line)
        if target:
            pending = slug(target[1])
        elif line.strip():
            if pending and i + 1 < len(lines) and is_adornment(lines[i + 1]):
                targets[line] = pending
            pending = None
    return targets


def mujoco_chunks(key, source, commit, max_chars, hard_max, min_chars):
    chunks = []
    for rel in source["only"]:
        path = source["dir"] / (rel + ".rst")
        text = prepare_mujoco(path.read_text())
        targets = heading_targets(text)
        text = re.sub(r"^\.\. _[^\n]+:\s*$", "", text, flags=re.M)
        for headings, body in find_sections(text.splitlines()):
            anchor = targets.get(headings[-1], slug(headings[-1])) if len(headings) > 1 else ""
            headings = [re.sub(r"`([^`<>]+?)\s*<[^`>]+>`_+", r"\1", h) for h in headings]
            blocks = to_blocks(body)
            pieces = []
            for block in blocks:
                code = (
                    re.search(r"(?m)^\s*\.\. code(?:-block)?::|::\s*$", block)
                    or block[:1].isspace()
                )
                pieces.extend(
                    [block] if code or len(block) <= hard_max else cut_huge(block, hard_max)
                )
            safe_max = max([hard_max] + [len(p) for p in pieces])
            for part in pack(pieces, max_chars, safe_max):
                if len(part.strip()) < min_chars:
                    continue
                page = source["url"].format(path=rel)
                chunks.append(
                    {
                        "source": key,
                        "version": source["label"],
                        "file": rel,
                        "title": " > ".join(headings) or rel,
                        "url": page + ("#" + anchor if anchor else ""),
                        "source_url": f"{source['repo']}/blob/{commit}/doc/{rel}.rst",
                        "doc_type": "guide",
                        "text": part.strip(),
                    }
                )
    return chunks
