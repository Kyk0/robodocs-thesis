"""Python API reference: one chunk per documented class or function, read from the source."""

import ast
import re
from pathlib import Path

from robodocs.indexing.parsers.rst import pack, to_blocks


def documented_modules(docs_dir):
    pages = {}
    for f in sorted(Path(docs_dir, "api").rglob("*.rst")):
        for m in re.findall(r"^\s*\.\. automodule::\s*(\S+)", f.read_text(errors="ignore"), re.M):
            pages.setdefault(m, f.relative_to(docs_dir).with_suffix("").as_posix())
    return pages


def module_name(py_file, code_root):
    parts = list(Path(py_file).relative_to(code_root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def page_module(module, pages):
    found = [m for m in pages if module == m or module.startswith(m + ".")]
    return max(found, key=len) if found else None


def is_private(module):
    return any(p.startswith("_") or p in ("test", "tests") for p in module.split("."))


def _sig(node):
    ret = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"{node.name}({ast.unparse(node.args)}){ret}"


def _fields(cls):
    out, body = [], cls.body
    for a, b in zip(body, body[1:] + [None]):
        if not isinstance(a, (ast.AnnAssign, ast.Assign)):
            continue
        target = a.target if isinstance(a, ast.AnnAssign) else a.targets[0]
        if not isinstance(target, ast.Name) or target.id.startswith("_"):
            continue
        line = target.id
        if isinstance(a, ast.AnnAssign):
            line += f": {ast.unparse(a.annotation)}"
        if a.value is not None:
            line += f" = {ast.unparse(a.value)}"
        doc = (
            b.value.value
            if isinstance(b, ast.Expr)
            and isinstance(b.value, ast.Constant)
            and isinstance(b.value.value, str)
            else ""
        )
        out.append(f"- {line}" + (f"\n    {' '.join(doc.split())}" if doc else ""))
    return out


def _chunks(header, body_text, max_chars, hard_max):
    blocks = to_blocks(body_text.split("\n")) if body_text.strip() else []
    room = max(200, max_chars - len(header) - 2)
    parts = pack(blocks, room, hard_max) if blocks else [""]
    return [f"{header}\n\n{p}".strip() for p in parts]


def symbols(tree, module):
    def walk(nodes, prefix):
        for n in nodes:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith(
                "_"
            ):
                doc = ast.get_docstring(n) or ""
                decos = [ast.unparse(d) for d in n.decorator_list]
                in_class = prefix != module
                if in_class and not doc:
                    continue
                kind = "property" if "property" in decos else "method" if in_class else "function"
                name = f"{prefix}.{n.name}"
                yield name, kind, f"{kind} {name}\n{_sig(n)}", doc, n.lineno, n.end_lineno
            elif isinstance(n, ast.ClassDef) and not n.name.startswith("_"):
                name = f"{prefix}.{n.name}"
                bases = ", ".join(ast.unparse(b) for b in n.bases)
                init = next(
                    (m for m in n.body if isinstance(m, ast.FunctionDef) and m.name == "__init__"),
                    None,
                )
                header = f"class {name}" + (f"({bases})" if bases else "")
                if init:
                    header += f"\n{_sig(init).replace('__init__', n.name, 1)}"
                body = ast.get_docstring(n) or ""
                fields = _fields(n)
                if fields:
                    body += "\n\nAttributes:\n\n" + "\n\n".join(fields)
                methods = [
                    m.name
                    for m in n.body
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and not m.name.startswith("_")
                ]
                if methods:
                    body += "\n\nMethods: " + ", ".join(methods)
                yield name, "class", header, body.strip(), n.lineno, n.end_lineno
                yield from walk(n.body, name)

    yield from walk(tree.body, module)


def api_chunks(code_roots, docs_dir, max_chars, hard_max):
    pages = documented_modules(docs_dir)
    out = []
    for root in code_roots:
        root = Path(root)
        for f in sorted(root.rglob("*.py")):
            module = module_name(f, root)
            page_mod = page_module(module, pages)
            if not page_mod or is_private(module):
                continue
            try:
                tree = ast.parse(f.read_text(errors="ignore"))
            except SyntaxError:
                continue
            for name, kind, header, body, a, b in symbols(tree, module):
                for text in _chunks(header, body, max_chars, hard_max):
                    out.append(
                        {
                            "symbol": name,
                            "kind": kind,
                            "module": module,
                            "page": pages[page_mod],
                            "page_module": page_mod,
                            "path": f,
                            "lines": (a, b),
                            "text": text,
                        }
                    )
    return out


if __name__ == "__main__":
    import collections
    import sys

    from robodocs.indexing.build import config

    cs = api_chunks(
        [Path(p) for p in sys.argv[2:]],
        Path(sys.argv[1]),
        config.MAX_CHUNK_CHARS,
        config.HARD_MAX_CHARS,
    )
    print(
        len(cs),
        "chunks,",
        len({c["symbol"] for c in cs}),
        "symbols,",
        len({c["page"] for c in cs}),
        "pages",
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
