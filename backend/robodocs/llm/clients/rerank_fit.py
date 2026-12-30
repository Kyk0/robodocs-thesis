"""Shorter and shorter versions of a query and a passage, for a reranker with a short context."""

import re
from collections.abc import Iterator

TOO_LONG = re.compile(
    r"context length|too long|longer than|max_model_len|maximum.{0,20}length", re.I
)
MIN_CHARS = 64


def is_length_error(message: str) -> bool:
    return bool(TOO_LONG.search(message))


def shorter_pairs(query: str, document: str, limit_chars: int) -> Iterator[tuple[str, str]]:
    budget = limit_chars
    while budget >= MIN_CHARS:
        if budget < len(query) + len(document):
            cut_query = query[: budget // 3]
            yield cut_query, document[: budget - len(cut_query)]
        budget //= 2
