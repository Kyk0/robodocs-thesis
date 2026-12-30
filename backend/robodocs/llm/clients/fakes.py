"""Deterministic stand-ins for the model servers, for tests and machines without a GPU."""

from __future__ import annotations

import hashlib
import math
import re
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from robodocs.llm.protocols import ChatEvent, Done, Message, Token, collect

FAKE_STREAM_PIECE = re.compile(r"\S+\s*|\s+")

CALLS_KEPT = 100
_WORD = re.compile(r"\w+")


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def _bucket(word: str, size: int) -> tuple[int, float]:
    digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
    number = int.from_bytes(digest, "big")
    return number % size, 1.0 if number >> 63 else -1.0


class _Fake:
    def is_healthy(self) -> bool:
        return True

    def close(self) -> None:
        pass


class FakeEmbedder(_Fake):
    def __init__(self, dimensions: int = 64, *, query_instruction: str = "") -> None:
        if dimensions < 2:
            raise ValueError("dimensions must be at least 2")
        self.dimensions = dimensions
        self.query_instruction = query_instruction
        self.calls: deque[list[str]] = deque(maxlen=CALLS_KEPT)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([self.query_instruction + text])[0]

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for word in _words(text):
            index, sign = _bucket(word, self.dimensions)
            vector[index] += sign
        norm = math.sqrt(math.fsum(x * x for x in vector))
        if not norm:
            return [1.0] + [0.0] * (self.dimensions - 1)
        return [x / norm for x in vector]


class FakeReranker(_Fake):
    def __init__(self, scores: dict[str, float] | None = None) -> None:
        self.scores = dict(scores or {})
        self.calls: deque[tuple[str, list[str]]] = deque(maxlen=CALLS_KEPT)

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        self.calls.append((query, list(documents)))
        wanted = set(_words(query))
        out = []
        for document in documents:
            if document in self.scores:
                out.append(self.scores[document])
            elif not wanted:
                out.append(0.0)
            else:
                out.append(len(wanted & set(_words(document))) / len(wanted))
        return out


Answer = str | Callable[[list[dict[str, str]]], str]


@dataclass
class FakeChatModel(_Fake):
    answer: Answer = "This is a fake answer [1]."
    finish_reason: str = "stop"
    calls: deque[tuple[list[dict[str, str]], dict[str, Any]]] = field(
        default_factory=lambda: deque(maxlen=CALLS_KEPT)
    )

    def stream(self, messages: Sequence[Message], **params: Any) -> Iterator[ChatEvent]:
        recorded = [dict(m) for m in messages]
        self.calls.append((recorded, dict(params)))
        text = self.answer(recorded) if callable(self.answer) else self.answer
        pieces = FAKE_STREAM_PIECE.findall(text)
        for piece in pieces:
            yield Token(piece)
        prompt_tokens = sum(len(_words(m.get("content", ""))) for m in recorded)
        usage = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": len(pieces),
            "total_tokens": prompt_tokens + len(pieces),
        }
        yield Done(finish_reason=self.finish_reason, usage=usage)

    def complete(self, messages: Sequence[Message], **params: Any) -> tuple[str, Done]:
        return collect(self.stream(messages, **params))
