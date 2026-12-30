"""From reranked candidates to the numbered excerpts of the prompt."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Sequence
from typing import Protocol

from langchain_core.documents import Document

from robodocs.rag.results import PartSpan, Source
from robodocs.storage.vector.chunks import Chunk

WORD = re.compile(r"\w+")

TWIN_FILE_SEPARATOR = re.compile(r"[-_/.]")

TokenCounter = Callable[[str], int]
Neighbours = Callable[[Chunk], list[tuple[int, Chunk]]]

TWIN_WORDS = frozenset(
    [
        "cpp",
        "py",
        "python",
        "ubuntu",
        "rhel",
        "debian",
        "fedora",
        "windows",
        "macos",
        "debs",
        "rpms",
    ]
)


class ExcerptTemplate(Protocol):
    def render(self, **values: object) -> str: ...


def words(text: str) -> set[str]:
    return set(WORD.findall(text.lower()))


def page_family(file: str, twin_words: Collection[str]) -> str:
    parts = TWIN_FILE_SEPARATOR.split(file.lower())
    return "-".join(t for t in parts if t and t not in twin_words)


def is_copy_from_other_page(
    doc: Document, kept: Sequence[Document], jaccard: float, twin_words: Collection[str]
) -> bool:
    m, a = doc.metadata, words(doc.page_content)
    for k in kept:
        km = k.metadata
        if (
            km["source"] != m["source"]
            or km["file"] == m["file"]
            or page_family(km["file"], twin_words) == page_family(m["file"], twin_words)
        ):
            continue
        b = words(k.page_content)
        if len(a & b) / max(1, len(a | b)) > jaccard:
            return True
    return False


def select(
    ranked: Sequence[Document],
    k: int,
    *,
    jaccard: float,
    twin_words: Collection[str] = TWIN_WORDS,
) -> list[Document]:
    picked: list[Document] = []
    sections: set[str] = set()
    for doc in ranked:
        section = doc.metadata["section_id"]
        if section in sections or is_copy_from_other_page(doc, picked, jaccard, twin_words):
            continue
        sections.add(section)
        picked.append(doc)
        if len(picked) == k:
            break
    return picked


def build_sources(
    picked: Sequence[Document],
    *,
    budget: int | None,
    expand: bool,
    count_tokens: TokenCounter,
    neighbours: Neighbours,
) -> tuple[list[Source], int]:
    cap = budget if budget is not None else float("inf")
    kept: list[tuple[Document, int]] = []
    used = 0
    for doc in picked:
        t = count_tokens(doc.page_content)
        if kept and used + t > cap:
            break
        kept.append((doc, t))
        used += t
    sources = []
    for n, (doc, _) in enumerate(kept, 1):
        m = doc.metadata
        first = Chunk(**{f: m[f] for f in Chunk.model_fields})
        parts = [(m["part"], m["id"], first)]
        if expand:
            for pid, chunk in neighbours(first):
                t = count_tokens(chunk.text)
                if used + t <= cap:
                    parts.append((chunk.part, pid, chunk))
                    used += t
        parts.sort(key=lambda p: p[0])
        sources.append(_source(doc, n, parts))
    return sources, used


def _source(doc: Document, n: int, parts: list[tuple[int, int, Chunk]]) -> Source:
    m = doc.metadata
    rerank = m.get("rerank_score")
    return Source(
        **{f: m[f] for f in Chunk.model_fields if f != "text"},
        id=m["id"],
        n=n,
        text="\n\n".join(c.text for _, _, c in parts),
        parts=[pid for _, pid, _ in parts],
        spans=[PartSpan(id=pid, start=c.char_start, end=c.char_end) for _, pid, c in parts],
        score=round(rerank if rerank is not None else m["score"], 4),
        vec_rank=m["dense_rank"],
        vec_score=_round(m["dense_score"], 4),
        bm25_rank=m["bm25_rank"],
        bm25_score=_round(m["bm25_score"], 2),
        rrf=round(m["score"], 4),
        rerank_score=_round(rerank, 4),
    )


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def format_excerpts(sources: Sequence[Source], template: ExcerptTemplate) -> str:
    return "\n\n".join(
        template.render(n=s.n, version=s.version, title=s.title, url=s.url, text=s.text)
        for s in sources
    )
