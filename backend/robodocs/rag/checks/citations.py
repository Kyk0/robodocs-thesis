"""Check an answer against its excerpts: cited numbers and code names."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from typing import Any

from robodocs.rag.checks import name_check, verifier
from robodocs.rag.results import Source

KnownWords = Callable[[Sequence[str], Sequence[str] | None], set[str]]


def _parts(names: Iterable[str]) -> list[str]:
    return sorted({p.lower() for n in names for p in name_check.parts(n)})


def cited_numbers(answer: str, sources: Sequence[Source]) -> list[int]:
    numbers = {s.n for s in sources}
    return [n for n in verifier.citations(answer) if n in numbers]


def verify(
    answer: str,
    sources: Sequence[Source],
    stack_sources: Sequence[str] | None,
    known_words: KnownWords,
) -> dict[str, Any]:
    hits = [s.model_dump() for s in sources]
    index_known = known_words(_parts(verifier.identifiers(answer)), stack_sources)
    return verifier.check(answer, hits, index_known)
