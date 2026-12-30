"""Group the excerpts of an answer into documentation pages for the sources panel."""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence

from robodocs.rag.results import Role, Source, SourcePage, Span
from robodocs.storage.vector.chunks import page_url

WORD = re.compile(r"\w+")

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "my",
        "of",
        "on",
        "or",
        "the",
        "this",
        "that",
        "to",
        "use",
        "what",
        "when",
        "which",
        "with",
        "without",
        "you",
        "your",
    ]
)


def matched_terms(question: str, source: Source) -> list[str]:
    have = set(WORD.findall(f"{source.title}\n{source.text}".lower()))
    found = [w for w in WORD.findall(question.lower()) if w not in STOPWORDS and w in have]
    return list(dict.fromkeys(found))


def why(
    terms: Sequence[str], stack_filtered: bool, rerank_score: float | None, max_terms: int = 4
) -> str | None:
    parts = []
    if terms:
        parts.append("matched: " + ", ".join(f"`{t}`" for t in terms[:max_terms]))
    if stack_filtered:
        parts.append("stack filter")
    if rerank_score is not None:
        parts.append(f"reranker {rerank_score:.2f}")
    return " · ".join(parts) or None


def group_pages(
    question: str,
    sources: Sequence[Source],
    cited: Sequence[int] | None,
    *,
    stack_filtered: bool = False,
) -> list[SourcePage]:
    by_page: dict[str, list[Source]] = {}
    for s in sources:
        by_page.setdefault(s.page_id, []).append(s)
    cited_set = set(cited or ())
    best = {pid: max(s.score for s in group) for pid, group in by_page.items()}

    order: list[str] = []
    for n in cited or ():
        pid = next((s.page_id for s in sources if s.n == n), None)
        if pid is not None and pid not in order:
            order.append(pid)
    chosen = [(pid, "cited") for pid in order]
    return [
        _page(question, by_page[pid], role, best[pid], cited_set, stack_filtered)
        for pid, role in chosen
    ]


def _page(
    question: str,
    group: list[Source],
    role: Role,
    score: float,
    cited: Collection[int],
    stack_filtered: bool,
) -> SourcePage:
    first = min(group, key=lambda s: s.chunk_index)
    spans = sorted(
        (
            Span(
                chunk_id=str(part.id),
                start=part.start,
                end=part.end,
                cited=s.n in cited,
                citation=s.n if s.n in cited else None,
            )
            for s in group
            for part in s.spans
        ),
        key=lambda span: span.start,
    )
    terms = list(dict.fromkeys(t for s in group for t in matched_terms(question, s)))
    reranked = [s.rerank_score for s in group if s.rerank_score is not None]
    return SourcePage(
        page_id=first.page_id,
        title=first.section_path[0] if first.section_path else first.title,
        site=first.site,
        version=first.version,
        stack=first.site,
        section_path=list(first.section_path),
        url=page_url(first.url) + (f"#{first.anchor}" if first.anchor else ""),
        role=role,
        score=round(score, 4),
        why=why(terms, stack_filtered, max(reranked) if reranked else None),
        spans=spans,
    )
