"""Put the code files that an RST page includes into the page text."""

import re
from pathlib import Path

DIRECTIVE = re.compile(r"^(\s*)\.\. (tutorial-formatter|literalinclude|raw)::\s*(.*)$")
LANG = {
    ".cpp": "c++",
    ".hpp": "c++",
    ".h": "c++",
    ".py": "python",
    ".xml": "xml",
    ".yaml": "yaml",
    ".launch": "xml",
    ".txt": "cmake",
}


def _flatten_subs(lines):
    subs, regular, name = {}, [], None
    for line in lines:
        if "BEGIN_SUB_TUTORIAL" in line:
            name = line.split("BEGIN_SUB_TUTORIAL", 1)[1].strip()
            subs[name] = []
        elif "END_SUB_TUTORIAL" in line and name is not None:
            name = None
        elif name is not None:
            subs[name].append(line)
        else:
            regular.append(line)
    out = []
    for line in regular:
        if "CALL_SUB_TUTORIAL" in line:
            out += subs.get(line.split("CALL_SUB_TUTORIAL", 1)[1].strip(), [])
        else:
            out.append(line)
    return out


def tutorial_to_rst(source, lang):
    lines = _flatten_subs(source.splitlines())
    start = next((i for i, line in enumerate(lines) if "BEGIN_TUTORIAL" in line), None)
    if start is None:
        return ""
    tag = lines[start].split("BEGIN_TUTORIAL", 1)[0].lstrip()
    out, code, seen_text = [], [], False

    def flush():
        while code and not code[-1].strip():
            code.pop()
        while code and not code[0].strip():
            code.pop(0)
        if code:
            out.extend(["", f".. code-block:: {lang}", ""] + ["   " + c for c in code] + [""])
        code.clear()

    for line in lines[start + 1 :]:
        if "END_TUTORIAL" in line:
            break
        stripped = line.lstrip()
        if stripped.startswith(tag.strip()):
            flush()
            out.append(stripped[len(tag) :].rstrip())
            seen_text = True
        elif seen_text:
            code.append(line.rstrip())
    flush()
    return "\n".join(out)


def _language(path):
    return "cmake" if path.name == "CMakeLists.txt" else LANG.get(path.suffix, "none")


def expand_includes(text, page_dir, root):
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
        while i < len(lines) and (
            not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > len(indent)
        ):
            i += 1
        if name == "raw":
            continue
        path = (Path(page_dir) / arg.strip()).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            continue
        body = path.read_text(errors="ignore")
        if name == "tutorial-formatter":
            new = tutorial_to_rst(body, _language(path)).splitlines()
        else:
            new = [f".. code-block:: {_language(path)}", ""] + [
                "   " + c for c in body.splitlines()
            ]
        out.extend([""] + [indent + c if c.strip() else "" for c in new] + [""])
    return "\n".join(out)
