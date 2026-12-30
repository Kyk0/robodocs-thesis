"""The boundary between the web API and the answer pipeline."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any, Protocol

from robodocs.rag.options import AskOptions


class AnswerEngine(Protocol):
    def default_top_k(self) -> int: ...

    def answer(
        self,
        question: str,
        options: AskOptions,
        *,
        stack: str = "",
        history: Sequence[dict[str, str]] = (),
    ) -> Any: ...

    def stream(
        self,
        question: str,
        options: AskOptions,
        *,
        stack: str = "",
        history: Sequence[dict[str, str]] = (),
    ) -> Iterator[Any]: ...

    def retrieve(self, question: str, stack: str = "", top_k: int | None = None) -> Any: ...

    def stack_sources(self, stack: str) -> list[str]: ...

    def chunks(self) -> Sequence[Mapping[str, Any]]: ...

    def page(self, page_id: str) -> dict[str, Any] | None: ...

    def close(self) -> None: ...


def as_dict(value: Any) -> dict[str, Any]:
    dump = getattr(value, "model_dump", None)
    return dump(mode="json") if dump is not None else dict(value)
