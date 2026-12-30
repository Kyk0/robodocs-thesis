"""Official example code: one chunk per function or class, with the comments above it."""

import ast
import fnmatch
import re
from pathlib import Path

from robodocs.indexing.parsers.cpp_api import class_head, func_name, scan

LANG = {".py": "python", ".cpp": "cpp", ".hpp": "cpp", ".h": "cpp", ".cc": "cpp", ".yaml": "yaml"}
TRIVIAL = re.compile(
    r"^\s*(import |from \S+ import |#include|using |if __name__|main\(\)|"
    r"namespace \w+|[{}]|}\s*// namespace|#|//|$)"
)


def wanted_files(root, include, exclude):
    for f in sorted(Path(root).rglob("*")):
        rel = f.relative_to(root).as_posix()
        if (
            f.is_file()
            and f.suffix in LANG
            and any(fnmatch.fnmatch(rel, p) for p in include)
            and not any(fnmatch.fnmatch(rel, p) for p in exclude)
        ):
            yield f, rel


def with_comments_above(lines, first):
    while first > 1 and re.match(r"\s*(#|//|/\*|\*)", lines[first - 2]):
        first -= 1
    return first


def python_items(text):
    items = []
    for n in ast.parse(text).body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = min([n.lineno] + [d.lineno for d in n.decorator_list])
            kind = "class" if isinstance(n, ast.ClassDef) else "function"
            cuts = [m.end_lineno for m in n.body] if kind == "class" else []
            items.append((n.name, kind, first, n.end_lineno, cuts))
    return items


def cpp_items(text):
    items, stack, pending, start = [], [], "", None
    for kind, c, line in scan(text):
        if kind != "code":
            continue
        depth = sum(s != "ns" for s in stack)
        if c == "{":
            if depth == 0:
                if re.match(r"\s*(inline\s+)?namespace\b|\s*extern\s*\"", pending):
                    stack.append("ns")
                else:
                    head = class_head(pending)
                    name = head[1] if head else func_name(pending)
                    stack.append(
                        ["item", name, "class" if head else "function", start, []]
                        if name
                        else "other"
                    )
            else:
                stack.append("other")
            pending, start = "", None
        elif c == "}":
            top = stack.pop() if stack else None
            if isinstance(top, list):
                items.append((top[1], top[2], top[3], line, top[4]))
            elif depth == 2 and isinstance(stack[-1], list) and stack[-1][2] == "class":
                stack[-1][4].append(line)
            pending, start = "", None
        elif c == ";":
            if depth == 1 and isinstance(stack[-1], list) and stack[-1][2] == "class":
                stack[-1][4].append(line)
            pending, start = "", None
        else:
            if start is None and not c.isspace():
                start = line
            pending += c
    return [(n, k, a, b, cuts) for n, k, a, b, cuts in items if a]


def split_item(lines, first, last, cuts, max_chars, only=None):
    size = lambda a, b: sum(
        len(lines[i - 1]) + 1 for i in range(a, b + 1) if only is None or i in only
    )
    if size(first, last) <= max_chars or not cuts:
        return [(first, last)]
    parts, a, prev = [], first, None
    for cut in [c for c in cuts if first <= c < last] + [last]:
        if prev is not None and size(a, cut) > max_chars:
            parts.append((a, prev))
            a = prev + 1
        prev = cut
    parts.append((a, last))
    if len(parts) > 1 and size(*parts[-1]) < max_chars // 4:
        parts[-2:] = [(parts[-2][0], last)]
    return parts


def file_summary(text, lang):
    if lang != "python":
        return ""
    try:
        doc = ast.get_docstring(ast.parse(text)) or ""
    except SyntaxError:
        return ""
    return " ".join(doc.split("\n\n")[0].split())


def licence_header_end(lines):
    n = 0
    while n < len(lines) and re.match(r"\s*(#|//|/\*|\*|$)", lines[n]):
        n += 1
    head = "\n".join(lines[:n])
    return n if re.search(r"copyright|licen[cs]e", head, re.I) else 0


def example_chunks(root, include, exclude, max_chars):
    out = []
    for f, rel in wanted_files(root, include, exclude):
        text = f.read_text(errors="ignore")
        lang = LANG[f.suffix]
        lines = text.split("\n")
        try:
            items = (
                python_items(text) if lang == "python" else cpp_items(text) if lang == "cpp" else []
            )
        except SyntaxError:
            continue
        summary = file_summary(text, lang)
        covered = set()

        def add(name, kind, numbers, prefix=""):
            code = prefix + "\n".join(lines[i - 1] for i in numbers).strip("\n")
            code = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", code)
            a, b = numbers[0], numbers[-1]
            head = f"Example code ({kind} {name}) from {rel}, lines {a}-{b}."
            out.append(
                {
                    "path": rel,
                    "name": name,
                    "kind": kind,
                    "lines": (a, b),
                    "title": f"{rel} > {name}",
                    "text": head
                    + (f"\nFile purpose: {summary}" if summary else "")
                    + f"\n\n```{lang}\n{code}\n```",
                }
            )

        for name, kind, decl, last, cuts in items:
            first = with_comments_above(lines, decl)
            covered.update(range(first, last + 1))
            parts = split_item(lines, first, last, cuts, max_chars)
            head = next(
                lines[i - 1] for i in range(decl, last + 1) if not re.match(r"\s*@", lines[i - 1])
            )
            head = head.rstrip() + (
                "  # ... (continued)\n" if lang == "python" else "  // ... (continued)\n"
            )
            for i, (a, b) in enumerate(parts):
                add(
                    name + (f" (part {i + 1}/{len(parts)})" if len(parts) > 1 else ""),
                    kind,
                    list(range(a, b + 1)),
                    head if i else "",
                )
        rest = [i for i in range(licence_header_end(lines) + 1, len(lines) + 1) if i not in covered]
        if sum(not TRIVIAL.match(lines[i - 1]) for i in rest) < 3:
            continue
        rest_set = set(rest)
        run_ends = [i for i in rest if i + 1 not in rest_set]
        for a, b in split_item(lines, rest[0], rest[-1], run_ends, max_chars, rest_set):
            add("(file-level code)", "module", [i for i in rest if a <= i <= b])
    return out


if __name__ == "__main__":
    import collections
    import sys

    from robodocs.indexing.build import config

    args = sys.argv[2:]
    inc = args[: args.index("-x")] if "-x" in args else args
    exc = args[args.index("-x") + 1 :] if "-x" in args else []
    cs = example_chunks(Path(sys.argv[1]), inc, exc, config.MAX_CHUNK_CHARS)
    print(
        len(cs),
        "chunks,",
        len({c["path"] for c in cs}),
        "files",
        dict(collections.Counter(c["kind"] for c in cs)),
    )
    lengths = sorted(len(c["text"]) for c in cs)
    print(
        "chars: median",
        lengths[len(lengths) // 2],
        "max",
        lengths[-1],
        "over MAX_CHUNK_CHARS:",
        sum(n > config.MAX_CHUNK_CHARS for n in lengths),
    )
