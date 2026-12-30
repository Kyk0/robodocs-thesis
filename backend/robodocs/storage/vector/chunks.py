"""What the index stores: a chunk of documentation, search options and hits, page and section ids."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

COLLECTION_VERSION = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")


_VERSION = COLLECTION_VERSION


class Chunk(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str
    version: str
    file: str
    title: str
    url: str
    source_url: str | None = None
    doc_type: str
    text: str
    section_id: str
    part: int = Field(ge=0)
    page_id: str
    chunk_index: int = Field(ge=0)
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    section_path: tuple[str, ...]
    site: str
    anchor: str = ""


class SearchOptions(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: Literal["hybrid", "dense", "bm25"] = "hybrid"
    candidates: int = Field(30, ge=1)
    limit: int = Field(30, ge=1)
    rrf_k: int = Field(60, ge=1)
    title_weight: float = Field(2.0, ge=0)
    bm25_k1: float = Field(1.2, ge=0)
    bm25_b: float = Field(0.75, ge=0, le=1)
    sources: tuple[str, ...] | None = None
    exclude_doc_types: tuple[str, ...] = ()


class Hit(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    chunk: Chunk
    score: float
    dense_rank: int | None = None
    dense_score: float | None = None
    bm25_rank: int | None = None
    bm25_score: float | None = None


PAGE_JOIN = "\n\n"


def section_id(source: str, version: str, file: str, title: str) -> str:
    key = "\x1f".join((source, version, file, title)).encode()
    return hashlib.sha1(key, usedforsecurity=False).hexdigest()[:16]


def page_url(url: str) -> str:
    return url.split("#", 1)[0]


def page_id(source: str, url: str) -> str:
    key = "\x1f".join((source, page_url(url))).encode()
    return hashlib.sha1(key, usedforsecurity=False).hexdigest()[:16]


def assign_sections(
    chunks: Sequence[Mapping[str, Any]], sites: Mapping[str, str] | None = None
) -> list[Chunk]:
    parts: Counter[str] = Counter()
    pages: Counter[str] = Counter()
    page_ends: dict[str, int] = {}
    out = []
    for c in chunks:
        sid = section_id(c["source"], c["version"], c["file"], c["title"])
        pid = page_id(c["source"], c["url"])
        start = page_ends[pid] + len(PAGE_JOIN) if pid in page_ends else 0
        end = start + len(c["text"])
        derived = {
            "section_id": sid,
            "part": parts[sid],
            "page_id": pid,
            "chunk_index": pages[pid],
            "char_start": start,
            "char_end": end,
            "section_path": tuple(c["title"].split(" > ")),
            "site": c.get("site") or (sites or {}).get(c["source"], c["source"]),
            "anchor": c["url"].split("#", 1)[1] if "#" in c["url"] else "",
        }
        out.append(Chunk(**{**c, **derived}))
        parts[sid] += 1
        pages[pid] += 1
        page_ends[pid] = end
    return out


def page_headings(chunks: Sequence[Chunk]) -> list[tuple[int, int, str]]:
    found = []
    path = chunks[0].section_path[:1]
    for chunk in chunks:
        new = chunk.section_path
        same = 0
        while same < min(len(path), len(new)) and path[same] == new[same]:
            same += 1
        found += [
            (chunk.char_start, level, " ".join(title.split()))
            for level, title in enumerate(new[same:], same + 1)
        ]
        path = new
    return found
