"""Expand Sphinx includes, substitutions and roles into plain text."""

import re
import textwrap
from pathlib import Path

DIRECTIVE = re.compile(r"^(\s*)\.\. (literalinclude|include)::\s*(.*)$")
SUBST_DEF = re.compile(r"^\.\. \|([^|]+)\| replace:: (.+)$", re.M)
ROLE = re.compile(r":[a-zA-Z:+_-]+:`([^`]+)`")
LANG = {
    ".cpp": "c++",
    ".hpp": "c++",
    ".h": "c++",
    ".py": "python",
    ".xml": "xml",
    ".idl": "idl",
    ".yaml": "yaml",
    ".json": "json",
    ".txt": "none",
    ".sh": "bash",
}


def _role_text(m):
    inner = m.group(1)
    label = re.match(r"^(.*?)\s*<[^<>]*>$", inner)
    return (label.group(1) if label else inner).lstrip("~!")


def read_substitutions(files):
    subs = {}
    for f in files:
        if Path(f).is_file():
            for name, value in SUBST_DEF.findall(Path(f).read_text(errors="ignore")):
                subs[name] = ROLE.sub(_role_text, value).strip()
    return subs


def _slice(body, opts):
    lines = body.splitlines()
    if "start-after" in opts:
        hit = next((i for i, line in enumerate(lines) if opts["start-after"] in line), None)
        lines = lines[hit + 1 :] if hit is not None else lines
    if "end-before" in opts:
        hit = next((i for i, line in enumerate(lines) if opts["end-before"] in line), None)
        lines = lines[:hit] if hit is not None else lines
    if "lines" in opts:
        keep = []
        for part in opts["lines"].split(","):
            a, _, b = part.strip().partition("-")
            if a.strip().isdigit():
                keep += lines[int(a) - 1 : int(b) if b.strip().isdigit() else int(a)]
        lines = keep
    text = "\n".join(lines)
    if opts.get("dedent", "").isdigit():
        text = textwrap.dedent(text) if int(opts["dedent"]) else text
    return text


def expand(text, page_dir, srcdir, root, subs, depth=0):
    lines, out, i = text.splitlines(), [], 0
    root = Path(root).resolve()
    while i < len(lines):
        m = DIRECTIVE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        indent, name, arg = m.groups()
        i += 1
        opts = {}
        while i < len(lines) and (
            not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > len(indent)
        ):
            o = re.match(r"^\s*:([a-z-]+):\s*(.*)$", lines[i])
            if o:
                opts[o.group(1)] = o.group(2).strip()
            i += 1
        arg = arg.strip()
        path = (
            (Path(srcdir) / arg.lstrip("/")) if arg.startswith("/") else Path(page_dir) / arg
        ).resolve()
        if arg.endswith(".include") or not path.is_relative_to(root) or not path.is_file():
            continue
        body = _slice(path.read_text(errors="ignore"), opts)
        if name == "literalinclude":
            lang = opts.get("language") or LANG.get(path.suffix, "none")
            new = [f".. code-block:: {lang}", ""] + ["   " + c for c in body.splitlines()]
        elif depth < 3:
            new = expand(body, path.parent, srcdir, root, {}, depth + 1).splitlines()
        else:
            continue
        out.extend([""] + [indent + c if c.strip() else "" for c in new] + [""])
    result = "\n".join(out)
    if subs and depth == 0:
        result = re.sub(r"\|([^|\s][^|\n]*?)\|", lambda m: subs.get(m.group(1), m.group(0)), result)
    return result
