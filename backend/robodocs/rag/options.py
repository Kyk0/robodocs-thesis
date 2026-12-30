"""What one request may change about its answer. Everything else is fixed by RagSettings."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class AskOptions:
    use_docs: bool = True
    top_k: int | None = None
    thinking: bool = False
    debug: bool = False
    generation: dict[str, Any] = field(default_factory=dict)

    def replace(self, **changes: Any) -> AskOptions:
        return AskOptions(**{**self.__dict__, **changes})
