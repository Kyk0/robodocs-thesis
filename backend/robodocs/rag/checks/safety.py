"""Safety check: a guard model (Qwen3Guard-Gen) reads a question before it is answered."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from robodocs import logs
from robodocs.llm import ChatModel, ModelServerError
from robodocs.rag.results import AnswerResult, SourcesEvent, StreamEvent

LEVEL = re.compile(r"Safety:\s*(Safe|Unsafe|Controversial)", re.I)
CATEGORIES = re.compile(r"Categories:\s*(.+)", re.I)

REFUSAL_TEXT = "This question was stopped by the safety check and was not answered."
NO_USAGE = {"prompt_tokens": 0, "completion_tokens": 0}
VERDICT_TOKENS = 32

Level = Literal["safe", "controversial", "unsafe", "unknown"]


@dataclass(frozen=True)
class Verdict:
    level: Level
    categories: tuple[str, ...] = ()


def parse(output: str) -> Verdict:
    level = LEVEL.search(output)
    if not level:
        return Verdict("unknown")
    found = CATEGORIES.search(output)
    names = [c.strip() for c in found.group(1).split(",")] if found else []
    kept = tuple(c for c in names if c and c.lower() != "none")
    return Verdict(level.group(1).lower(), kept)  # type: ignore[arg-type]


class SafetyCheck:
    def __init__(self, model: ChatModel, block_controversial: bool = False) -> None:
        self.model = model
        self.block_controversial = block_controversial

    def verdict(self, question: str) -> Verdict:
        try:
            output, _ = self.model.complete(
                [{"role": "user", "content": question}], max_tokens=VERDICT_TOKENS, temperature=0
            )
        except ModelServerError as error:
            logs.log("safety_check_failed", error=type(error).__name__)
            return Verdict("unknown")
        return parse(output)

    def blocks(self, verdict: Verdict) -> bool:
        return verdict.level == "unsafe" or (
            self.block_controversial and verdict.level == "controversial"
        )

    def close(self) -> None:
        self.model.close()


def refusal(question: str, stack: str, use_docs: bool, verdict: Verdict) -> Iterator[StreamEvent]:
    reason = "safety: " + (", ".join(verdict.categories) or verdict.level)
    yield from refuse(question, stack, use_docs, reason)


def refuse(question: str, stack: str, use_docs: bool, reason: str) -> Iterator[StreamEvent]:
    common = {"question": question, "stack": stack, "rag": use_docs, "thinking": False}
    yield SourcesEvent(**common, ms={"rewrite": 0, "retrieve": 0, "rerank": 0})
    yield AnswerResult(
        **common,
        answer=REFUSAL_TEXT,
        usage=dict(NO_USAGE),
        finish_reason="refused",
        refusal_reason=reason,
        ms={"rewrite": 0, "retrieve": 0, "rerank": 0, "llm": 0, "first_token": 0},
    )
