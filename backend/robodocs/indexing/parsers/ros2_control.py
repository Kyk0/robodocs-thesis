"""ros2_control pages: turn parameter YAML files into readable text."""

import json
import re
from pathlib import Path

import yaml

PARAMETERS = re.compile(r"^(\s*)\.\. generate_parameter_library_(details|default)::\s*$")


def parameter_text(tree, prefix="", context=None):
    out = []
    context = context or {}
    for name, item in tree.items():
        if not isinstance(item, dict):
            continue
        key = prefix + name
        if key in context:
            out.append(f"``{key}``:\n\n{context[key]}")
        if "type" not in item:
            out.extend(parameter_text(item, key + ".", context))
            continue
        fields = [f"Parameter ``{key}`` ({item['type']}).", str(item.get("description", ""))]
        for field in ("default_value", "read_only", "validation"):
            if field in item:
                fields.append(f"{field}: {json.dumps(item[field], ensure_ascii=False)}.")
        out.append(" ".join(fields))
    return out


def prepare_control(text, page_dir, root, distro, commit):
    text = text.replace("{DISTRO}", distro).replace("{REPOS_FILE_BRANCH}", commit)
    lines = text.splitlines()
    out, i = [], 0
    while i < len(lines):
        if lines[i].startswith(":github_url:"):
            i += 1
            continue
        match = PARAMETERS.match(lines[i])
        if not match:
            out.append(lines[i])
            i += 1
            continue
        indent, kind = match.groups()
        i += 1
        body = []
        while i < len(lines) and (
            not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > len(indent)
        ):
            if lines[i].strip():
                body.append(lines[i].strip())
            i += 1
        if not body:
            raise ValueError("parameter directive has no YAML path")

        def read_yaml(relative):
            path = (Path(page_dir) / relative).resolve()
            if not path.is_relative_to(Path(root).resolve()) or not path.is_file():
                raise ValueError(f"parameter YAML missing or outside clone: {relative}")
            return yaml.safe_load(path.read_text())

        if kind == "default":
            out.extend(["", "Default values are listed with each parameter above.", ""])
            continue
        schema = read_yaml(body[0])
        context = read_yaml(body[1]) if len(body) > 1 else {}
        if not isinstance(schema, dict) or len(schema) != 1:
            raise ValueError(f"expected one parameter namespace: {body[0]}")
        out.extend(
            [""]
            + [p + "\n" for p in parameter_text(next(iter(schema.values())), context=context)]
            + [""]
        )
    return "\n".join(out)
