"""Prompt templates kept as Markdown files, loaded by name and version."""

from __future__ import annotations

import re
import string
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from types import MappingProxyType

import yaml

_FRONT_MATTER = re.compile(r"\A---\n(?P<meta>.*?)\n---\n\n(?P<body>.*)\n\Z", re.S)

_FILE_NAME = re.compile(r"(?P<stem>[a-z0-9][a-z0-9-]*)\.(?P<version>v[0-9]+)\.md")

_NAME = re.compile(r"[a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9-]*)*")

__all__ = ["PROMPT_DIR", "Prompt", "PromptError", "PromptLibrary", "get", "library"]

PROMPT_DIR = Path(__file__).resolve().parent

_README = "README.md"
_REQUIRED_KEYS = {"name", "version", "description", "variables"}


class PromptError(ValueError):
    pass


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    description: str
    variables: Mapping[str, str]
    template: str
    path: Path = field(compare=False)

    def render(self, **values: object) -> str:
        missing = [v for v in self.variables if v not in values]
        unknown = sorted(set(values) - set(self.variables))
        problems = []
        if missing:
            problems.append(f"missing variables {missing}")
        if unknown:
            problems.append(f"unknown variables {unknown}")
        if problems:
            raise PromptError(f"prompt {self.name} {self.version}: " + "; ".join(problems))
        return self.template.format(**values)

    @property
    def number(self) -> int:
        return int(self.version[1:])


def _placeholders(template: str, where: str = "template") -> list[str]:
    names: list[str] = []
    try:
        parsed = list(string.Formatter().parse(template))
    except ValueError as err:
        raise PromptError(f"{where}: {err}") from None
    for _literal, name, spec, conversion in parsed:
        if name is None:
            continue
        if not name.isidentifier() or spec or conversion:
            raise PromptError(
                f"{where}: placeholder {{{name}}} must be a plain name like {{question}}"
            )
        if name not in names:
            names.append(name)
    return names


def _parse(text: str, path: Path, root: Path) -> Prompt:
    where = str(path)
    match = _FRONT_MATTER.match(text)
    if not match:
        raise PromptError(
            f"{where}: expected '---', YAML front matter, '---', one blank line, the template "
            "and a final newline"
        )
    try:
        meta = yaml.safe_load(match["meta"])
    except yaml.YAMLError as err:
        raise PromptError(f"{where}: front matter is not valid YAML: {err}") from None
    if not isinstance(meta, dict) or set(meta) != _REQUIRED_KEYS:
        keys = sorted(meta) if isinstance(meta, dict) else meta
        raise PromptError(
            f"{where}: front matter needs exactly {sorted(_REQUIRED_KEYS)}, got {keys}"
        )

    file_name = _FILE_NAME.fullmatch(path.name)
    if not file_name:
        raise PromptError(f"{where}: file name must be <name>.v<N>.md in lowercase")
    expected_name = path.relative_to(root).parent.joinpath(file_name["stem"]).as_posix()
    if meta["name"] != expected_name or meta["version"] != file_name["version"]:
        raise PromptError(
            f"{where}: front matter says {meta['name']!r} {meta['version']!r}, "
            f"the path says {expected_name!r} {file_name['version']!r}"
        )
    if not isinstance(meta["description"], str) or not meta["description"].strip():
        raise PromptError(f"{where}: description must be a non-empty string")

    variables = meta["variables"]
    if not isinstance(variables, dict) or not all(
        isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in variables.items()
    ):
        raise PromptError(f"{where}: variables must map each name to a short description")
    template = match["body"]
    used = _placeholders(template, where)
    if set(used) != set(variables):
        raise PromptError(
            f"{where}: declared variables {sorted(variables)} differ from the placeholders "
            f"in the template {sorted(used)}"
        )
    return Prompt(
        name=meta["name"],
        version=meta["version"],
        description=meta["description"].strip(),
        variables=MappingProxyType(dict(variables)),
        template=template,
        path=path,
    )


class PromptLibrary:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)

    @cached_property
    def _prompts(self) -> dict[str, dict[str, Prompt]]:
        if not self.root.is_dir():
            raise PromptError(f"prompt folder not found: {self.root}")
        found: dict[str, dict[str, Prompt]] = {}
        for path in sorted(self.root.rglob("*.md")):
            if path.name == _README:
                continue
            prompt = _parse(path.read_text(encoding="utf-8"), path, self.root)
            found.setdefault(prompt.name, {})[prompt.version] = prompt
        return {
            name: dict(sorted(versions.items(), key=lambda item: item[1].number))
            for name, versions in sorted(found.items())
        }

    def names(self) -> list[str]:
        return list(self._prompts)

    def versions(self, name: str) -> list[str]:
        return list(self._versions_of(name))

    def all(self) -> list[Prompt]:
        return [p for versions in self._prompts.values() for p in versions.values()]

    def get(self, name: str, version: str | None = None) -> Prompt:
        versions = self._versions_of(name)
        if version is None:
            if len(versions) != 1:
                raise PromptError(f"prompt {name} has versions {list(versions)}: name one")
            return next(iter(versions.values()))
        if version not in versions:
            raise PromptError(f"prompt {name} has no version {version!r}; it has {list(versions)}")
        return versions[version]

    def _versions_of(self, name: str) -> dict[str, Prompt]:
        if not _NAME.fullmatch(name):
            raise PromptError(f"bad prompt name {name!r}")
        if name not in self._prompts:
            raise PromptError(f"unknown prompt {name!r} in {self.root}")
        return self._prompts[name]


library = PromptLibrary(PROMPT_DIR)


def get(name: str, version: str | None = None) -> Prompt:
    return library.get(name, version)
