"""The build manifest: sources, commits and settings that went into an index version."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from robodocs.indexing.build import config
from robodocs.indexing.sources.catalogue import Source


class SourceRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    label: str
    tool: str
    domain: str
    kind: str
    repo: str
    ref: str
    commit: str
    licence: str
    terms: str
    chunks: int = Field(ge=0)

    @classmethod
    def of(cls, source: Source, commit: str, chunks: int) -> SourceRecord:
        return cls(
            label=source.label,
            tool=source.tool,
            domain=source.domain,
            kind=source.kind or "rst",
            repo=source.repo,
            ref=source.ref,
            commit=commit,
            licence=source.licence,
            terms=source.terms,
            chunks=chunks,
        )


class Chunking(BaseModel):
    model_config = ConfigDict(frozen=True)

    max_chunk_chars: int
    hard_max_chars: int
    min_chunk_chars: int
    overlap_blocks: int
    cpp_undocumented: bool

    @classmethod
    def current(cls) -> Chunking:
        return cls(
            max_chunk_chars=config.MAX_CHUNK_CHARS,
            hard_max_chars=config.HARD_MAX_CHARS,
            min_chunk_chars=config.MIN_CHUNK_CHARS,
            overlap_blocks=config.CHUNK_OVERLAP_BLOCKS,
            cpp_undocumented=config.CPP_UNDOCUMENTED,
        )


class BuildManifest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    version: str
    built: str
    seconds: int = Field(ge=0)
    catalogue_sha256: str
    embed_model: str
    embed_revision: str
    dim: int = Field(ge=1)
    chunking: Chunking
    partial: bool
    chunks: int = Field(ge=0)
    embedded: int = Field(ge=0)
    sources: dict[str, SourceRecord]

    def dump(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def catalogue_digest(path: Path | None = None) -> str:
    if path is None:
        from importlib import resources

        data = resources.files("robodocs.indexing.sources").joinpath("catalogue.yaml").read_bytes()
    else:
        data = path.read_bytes()
    return hashlib.sha256(data).hexdigest()


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M")


def manifest_path(data: Path, version: str) -> Path:
    return data / "manifests" / f"{version}.json"


def write_manifest(data: Path, manifest: BuildManifest) -> Path:
    path = manifest_path(data, manifest.version)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(manifest.model_dump_json(indent=2) + "\n")
    return path
