"""What the rest of the app may expect from a model, whatever serves it."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

Message = Mapping[str, str]


@runtime_checkable
class ModelClient(Protocol):
    def is_healthy(self) -> bool: ...

    def close(self) -> None: ...


@runtime_checkable
class Embedder(ModelClient, Protocol):
    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


@runtime_checkable
class Reranker(ModelClient, Protocol):
    def score(self, query: str, documents: Sequence[str]) -> list[float]: ...


@dataclass(frozen=True)
class Token:
    text: str


@dataclass(frozen=True)
class Done:
    finish_reason: str | None
    usage: Mapping[str, int] = field(default_factory=dict)
    reasoning_chars: int = 0


ChatEvent = Token | Done


@runtime_checkable
class ChatModel(ModelClient, Protocol):
    def stream(self, messages: Sequence[Message], **params: Any) -> Iterator[ChatEvent]: ...

    def complete(self, messages: Sequence[Message], **params: Any) -> tuple[str, Done]: ...


def collect(events: Iterator[ChatEvent]) -> tuple[str, Done]:
    parts: list[str] = []
    done = Done(finish_reason=None)
    for event in events:
        if isinstance(event, Token):
            parts.append(event.text)
        else:
            done = event
    return "".join(parts), done
