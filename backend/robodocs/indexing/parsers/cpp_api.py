"""C++ API reference: one chunk per documented symbol of a header file."""

import re
from pathlib import Path

from robodocs.indexing.parsers.python_api import _chunks

NOISE = re.compile(
    r"\b[A-Z][A-Z0-9_]*_(PUBLIC|LOCAL|PUBLIC_TYPE|EXPORT)\b|\bRCUTILS_WARN_UNUSED\b"
    r"|\bRCPPUTILS_TSA_\w+\([^)]*\)"
)
MACRO_LINE = re.compile(r"^\s*[A-Z][A-Z0-9_]*\(.*\)\s*$")
HIDDEN_NAMESPACES = {"detail", "details", "internal", "impl", "std"}
DOXY_WORDS = {
    "param": "Parameter",
    "tparam": "Template parameter",
    "return": "Returns",
    "returns": "Returns",
    "throws": "Throws",
    "throw": "Throws",
    "sa": "See also",
    "see": "See also",
    "note": "Note:",
    "warning": "Warning:",
    "deprecated": "Deprecated:",
}


def clean_doc(lines):
    out = []
    for ln in lines:
        ln = re.sub(r"^\s*(///<?|//!|/\*\*|/\*!|\*/|\*(?!/))", "", ln.rstrip())
        ln = re.sub(r"\*/\s*$", "", ln)
        ln = ln[1:] if ln.startswith(" ") else ln
        ln = re.sub(r"[\\@]brief\s*", "", ln)
        ln = re.sub(r"[\\@](\w+)", lambda m: DOXY_WORDS.get(m.group(1), m.group(1)), ln)
        out.append(ln)
    return "\n".join(out).strip()


def tidy(code):
    code = NOISE.sub("", code)
    return re.sub(r"\s+", " ", code).replace("( ", "(").replace(" )", ")").strip()


def strip_template(code):
    m = re.match(r"\s*template\s*<", code)
    if not m:
        return code
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"<": 1, ">": -1}.get(code[i], 0)
        i += 1
    return strip_template(code[i:])


def func_name(code):
    code = re.sub(r"\[\[.*?\]\]", "", strip_template(code))
    if re.match(r"\s*(class|struct|union|enum|typedef|using)\b", tidy(code)):
        return None
    m = re.search(r"\boperator\s*(\(\)|[^\s(]+)\s*\(", code) or re.search(
        r"(~?[A-Za-z_][\w:]*)\s*\(", code
    )
    if not m or "=" in code[: m.start()]:
        return None
    return m.group(0).rstrip("(").strip().replace(" ", "")


def class_head(code):
    m = re.match(
        r"(class|struct)\s+([A-Za-z_]\w*)\s*(final)?\s*(:(?!:)\s*(.*))?$",
        tidy(strip_template(code)),
        re.S,
    )
    return (m.group(1), m.group(2), (m.group(5) or "").strip()) if m else None


def scan(text):
    i, line, n = 0, 1, len(text)
    at_line_start = True
    while i < n:
        c = text[i]
        if at_line_start and c in " \t":
            i += 1
            continue
        if at_line_start and c == "#":
            while i < n and not (text[i] == "\n" and text[i - 1] != "\\"):
                line += text[i] == "\n"
                i += 1
            continue
        at_line_start = False
        if text.startswith("//", i):
            end = text.find("\n", i)
            end = n if end < 0 else end
            if text.startswith(("///", "//!"), i) and not text.startswith(
                ("////", "///<", "//!<"), i
            ):
                yield "doc", [text[i:end]], line
            i = end
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            block = text[i:end]
            if block.startswith(("/**", "/*!")) and not block.startswith(("/**<", "/*!<", "/***")):
                yield "doc", block.split("\n"), line
            line += block.count("\n")
            i = end
            continue
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            yield "code", c + c, line
            line += text[i:j].count("\n")
            i = j + 1
            continue
        if c == "\n":
            line += 1
            at_line_start = True
        yield "code", c, line
        i += 1


def header_symbols(text, undocumented=False):
    stack = [{"kind": "namespace", "name": ""}]
    buf, buf_line, doc, paren = "", None, [], 0
    out = []

    def qual(name):
        parts = [s["name"] for s in stack if s["kind"] in ("namespace", "class") and s["name"]]
        return "::".join(parts + [name])

    def visible():
        for s in stack:
            if s["kind"] == "other" or s.get("hidden"):
                return False
        if not any(s["kind"] == "namespace" and s["name"] for s in stack):
            return False
        top = stack[-1]
        return top["kind"] == "namespace" or top["access"] == "public"

    def take_access(code):
        while True:
            m = re.match(r"\s*(public|private|protected)\s*:(?!:)", code)
            if not m:
                return code
            if stack[-1]["kind"] == "class":
                stack[-1]["access"] = m.group(1)
            code = code[m.end() :]

    def declaration(code, first, last, opens_body):
        code = take_access(code)
        if not code.strip() or not visible():
            return None
        top = stack[-1]
        sig = tidy(code)
        if re.match(r"(friend|static_assert|using namespace)\b", sig):
            return None
        name = func_name(code)
        text = clean_doc(doc)
        if name:
            short = name.split("::")[-1]
            if short.startswith("~") or (short.startswith("operator") and not text):
                return None
            if top["kind"] == "class":
                top["methods"].append(short)
                if not text and not undocumented:
                    return None
                kind = "constructor" if short == top["name"] else "method"
            else:
                kind = "function"
            sig = re.sub(r"\)\s*:(?!:).*$", ")", sig)
            out.append(
                {
                    "name": qual(short),
                    "kind": kind,
                    "header": f"{kind} {qual(short)}\n{sig}",
                    "body": text,
                    "lines": (first, last),
                    "class": (top["kw"], top["qual"]) if top["kind"] == "class" else None,
                }
            )
        elif text and top["kind"] == "class" and not opens_body:
            top["fields"].append(f"- {sig}\n    {' '.join(text.split())}")
        elif text and re.match(r"(using|typedef|enum)\b", sig):
            m = re.match(r"(enum(\s+class|\s+struct)?|using)\s+(\w+)", sig)
            tname = m.group(3) if m else re.findall(r"\w+", sig)[-1]
            out.append(
                {
                    "name": qual(tname),
                    "kind": "type",
                    "header": f"type {sig}",
                    "body": text,
                    "lines": (first, last),
                    "class": None,
                }
            )
            return out[-1]
        return None

    for ev, val, ln in scan(text):
        if ev == "doc":
            if buf.strip() and not take_access(buf).strip():
                buf = ""
            if not buf.strip():
                doc += val
            continue
        c = val
        if stack[-1].get("enum") is not None:
            stack[-1]["enum"].append(c)
        if (
            c == "\n"
            and MACRO_LINE.match(buf.split("\n")[-1])
            and not take_access(buf[: buf.rfind("\n") + 1]).strip()
        ):
            buf = ""
            continue
        if c in "()":
            paren += 1 if c == "(" else -1
        if paren > 0 or c not in "{};":
            if buf_line is None and not c.isspace():
                buf_line = ln
            buf += c
            continue
        code = take_access(buf)
        if c == ";":
            if stack[-1]["kind"] != "other":
                declaration(code, buf_line, ln, False)
        elif c == "{":
            entry = {"kind": "other", "name": ""}
            ns = re.match(r"\s*(inline\s+)?namespace\s*([\w:]*)\s*$", code)
            head = class_head(code) if stack[-1]["kind"] != "other" else None
            if stack[-1]["kind"] == "other":
                pass
            elif ns or re.match(r'\s*extern\s*""\s*$', code):
                name = ns.group(2) if ns else ""
                entry = {
                    "kind": "namespace",
                    "name": name,
                    "hidden": bool(set(name.split("::")) & HIDDEN_NAMESPACES),
                }
            elif head:
                kw, name, bases = head
                entry = {
                    "kind": "class",
                    "kw": kw,
                    "name": name,
                    "access": "public" if kw == "struct" else "private",
                    "methods": [],
                    "fields": [],
                    "doc": clean_doc(doc),
                    "first": buf_line,
                    "visible": visible(),
                    "qual": qual(name),
                    "header": f"class {qual(name)}" + (f" : {tidy(bases)}" if bases else ""),
                }
            elif re.match(r"\s*(typedef\s+)?enum\b", code):
                item = declaration(code, buf_line, ln, True)
                if item:
                    entry["enum"], entry["item"] = [], item
            elif re.match(r"\s*(class|struct|union)\b", tidy(strip_template(code))):
                pass
            else:
                declaration(code, buf_line, ln, True)
            stack.append(entry)
        else:
            if len(stack) > 1:
                s = stack.pop()
                if s.get("enum") is not None:
                    values = re.sub(r"\s+", " ", "".join(s["enum"][:-1])).strip()
                    s["item"]["body"] += f"\n\nValues: {values}"
                    s["item"]["lines"] = (s["item"]["lines"][0], ln)
                if s["kind"] == "class" and s["visible"]:
                    body = s["doc"]
                    if s["fields"]:
                        body += "\n\nMembers:\n\n" + "\n\n".join(s["fields"])
                    if s["methods"]:
                        body += "\n\nMethods: " + ", ".join(dict.fromkeys(s["methods"]))
                    out.append(
                        {
                            "name": s["qual"],
                            "kind": "class",
                            "header": s["header"],
                            "body": body.strip(),
                            "lines": (s["first"], ln),
                            "class": (s["kw"], s["qual"]),
                        }
                    )
        buf, buf_line, doc = "", None, []
    return out


def doxygen_page(package, kind, qualname):
    return f"{package}/generated/{kind}{qualname.replace('_', '__').replace('::', '_1_1')}"


def cpp_api_chunks(packages, root, max_chars, hard_max, undocumented=False):
    out = []
    for pkg in packages:
        inc = Path(root, pkg, "include")
        for f in sorted(p for p in inc.rglob("*") if p.suffix in (".hpp", ".h")):
            for s in header_symbols(f.read_text(errors="ignore"), undocumented):
                page = s["class"] and doxygen_page(pkg, *s["class"])
                for text in _chunks(s["header"], s["body"], max_chars, hard_max):
                    out.append(
                        {
                            "symbol": s["name"],
                            "kind": s["kind"],
                            "page": page,
                            "path": f,
                            "lines": s["lines"],
                            "text": text,
                        }
                    )
    return out


if __name__ == "__main__":
    import collections
    import sys

    from robodocs.indexing.build import config

    cs = cpp_api_chunks(
        sys.argv[2:],
        Path(sys.argv[1]),
        config.MAX_CHUNK_CHARS,
        config.HARD_MAX_CHARS,
        config.CPP_UNDOCUMENTED,
    )
    print(
        len(cs),
        "chunks,",
        len({c["symbol"] for c in cs}),
        "symbols,",
        len({c["page"] for c in cs if c["page"]}),
        "class pages",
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
