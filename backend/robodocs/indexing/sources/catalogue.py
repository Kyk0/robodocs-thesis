"""Typed loader for catalogue.yaml (documentation sources) and stacks.yaml (stack choices)."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from importlib import resources
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

SourceKind = Literal[
    "rst", "markdown", "example_code", "python_api", "cpp_api", "ros2_control", "mujoco"
]

Names = tuple[str, ...]

LEGACY_DEFAULTS: dict[str, list[str]] = {"skip": [], "own_release_notes": []}


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class SphinxExpand(_Strict):
    srcdir: str
    aliases: Names = ()


class Source(_Strict):
    key: str = Field(pattern=r"^[a-z0-9][a-z0-9.\-]*$")

    label: str = Field(min_length=1)
    tool: str = Field(min_length=1)
    domain: str = Field(min_length=1)
    repo: str = Field(pattern=r"^https://\S+$")
    ref: str = Field(min_length=1)
    dir: Path
    stack_words: Names = Field(min_length=1)
    licence: str = Field(min_length=1)
    terms: str = Field(pattern=r"^https://\S+$")

    kind: SourceKind | None = None
    url: str | None = Field(None, pattern=r"^https://\S*\{path\}\S*$")
    skip: Names | None = None
    only: Names | None = None
    own_release_notes: Names | None = None
    release_notes: Names | None = None
    include: Names | None = None
    exclude: Names | None = None
    code_roots: Names | None = None
    packages: Names | None = None
    docs_dir: str | None = None
    nav: str | None = None
    ext: str | None = None
    anchors: Literal["sphinx", "hf"] | None = None
    distro: str | None = None
    tables_to_text: bool | None = None
    expand_includes: bool | None = None
    html_urls: bool | None = None
    variables: dict[str, str] | None = None
    sphinx_expand: SphinxExpand | None = None
    sparse: Names | None = None

    @field_validator("dir")
    @classmethod
    def _relative(cls, value: Path) -> Path:
        if value.is_absolute() or ".." in value.parts:
            raise ValueError("must be a path inside the raw folder, without '..'")
        return value

    @property
    def clone(self) -> str:
        return self.dir.parts[0]

    def folder(self, raw: Path) -> Path:
        return raw / self.dir

    def legacy(self, raw: Path) -> dict[str, Any]:
        data = self.model_dump(exclude={"key", "sparse"}, exclude_unset=True)
        out: dict[str, Any] = {name: list(default) for name, default in LEGACY_DEFAULTS.items()}
        for name, value in data.items():
            if name == "dir":
                value = self.folder(raw)
            elif isinstance(value, tuple):
                value = list(value)
            elif name == "sphinx_expand":
                value = {**value, "aliases": list(value["aliases"])}
            out[name] = value
        return out


class Catalogue(Mapping[str, Source]):
    def __init__(self, sources: list[Source]):
        self._sources = {s.key: s for s in sources}
        if len(self._sources) != len(sources):
            raise ValueError("catalogue: a source key appears twice")
        first: dict[str, Source] = {}
        for s in sources:
            other = first.setdefault(s.clone, s)
            if (other.repo, other.ref) != (s.repo, s.ref):
                raise ValueError(
                    f"catalogue: {other.key} and {s.key} share the clone {s.clone!r} "
                    "but name different repos or refs"
                )

    def __getitem__(self, key: str) -> Source:
        return self._sources[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._sources)

    def __len__(self) -> int:
        return len(self._sources)

    def labels(self) -> set[str]:
        return {s.label for s in self._sources.values()}

    def for_stack(self, stack: str) -> list[str]:
        text = stack.lower()
        found = [k for k, s in self._sources.items() if any(w in text for w in s.stack_words)]
        return found or list(self._sources)

    def legacy(self, raw: Path) -> dict[str, dict[str, Any]]:
        return {key: s.legacy(raw) for key, s in self._sources.items()}


class Stacks(_Strict):
    ros: Names = Field(min_length=1)
    isaac: str = Field(min_length=1)
    extra: Names = ()
    other_labels: Names = ()
    aliases: dict[str, str] = Field(default_factory=dict)

    def choices(self) -> dict[str, Any]:
        return {"ros": list(self.ros), "isaac": self.isaac, "extra": list(self.extra)}

    def labels(self) -> tuple[str, ...]:
        return (*self.ros, self.isaac, *self.extra, *self.other_labels)


class _UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise ValueError(f"duplicate key {key!r} (line {key_node.start_mark.line + 1})")
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def _read_yaml(name: str, path: Path | None) -> Any:
    if path is None:
        text = resources.files(__package__).joinpath(name).read_text(encoding="utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    try:
        return yaml.load(
            text,
            Loader=_UniqueKeyLoader,
        )
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from None


def load_catalogue(path: Path | None = None) -> Catalogue:
    data = _read_yaml("catalogue.yaml", path)
    if not isinstance(data, dict) or not data:
        raise ValueError("catalogue: the file must map source keys to entries")
    sources = []
    for key, entry in data.items():
        if not isinstance(entry, dict):
            raise ValueError(f"catalogue: source {key!r} must be a mapping")
        if "key" in entry:
            raise ValueError(f"catalogue: source {key!r}: the key is the entry name, not a field")
        try:
            sources.append(Source(key=key, **entry))
        except ValidationError as error:
            raise ValueError(f"catalogue: source {key!r} is invalid:\n{error}") from None
    return Catalogue(sources)


def load_stacks(path: Path | None = None, catalogue: Catalogue | None = None) -> Stacks:
    data = _read_yaml("stacks.yaml", path)
    if not isinstance(data, dict):
        raise ValueError("stacks: the file must be a mapping (ros, isaac, extra, ...)")
    try:
        stacks = Stacks(**data)
    except ValidationError as error:
        raise ValueError(f"stacks: invalid file:\n{error}") from None
    if catalogue is not None:
        offered = (*stacks.ros, stacks.isaac, *stacks.extra)
        unknown = [label for label in offered if label not in catalogue.labels()]
        if unknown:
            raise ValueError(f"stacks: no source has the label(s) {unknown}")
    return stacks
