"""Follow-up questions: check the history and rewrite the question to stand alone."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda

from robodocs.config import get_settings
from robodocs.rag.checks import guard
from robodocs.rag.generation.prompting import PromptSet
from robodocs.rag.results import FollowUp

HISTORY_TURNS = 3
HISTORY_ANSWER_CHARS = 1500


def clean_history(history):
    if history in (None, []):
        return []
    if not isinstance(history, list) or not all(isinstance(t, dict) for t in history):
        raise guard.Rejected(400, '\'history\' must be a list of {"question", "answer"} objects')
    out = []
    for t in history[-HISTORY_TURNS:]:
        q = guard.clean_text(
            t.get("question", ""), get_settings().limits.max_question_chars, "history question"
        )
        a = guard.clean_text(t.get("answer") or "", 10**9, "history answer", allow_empty=True)
        out.append({"question": q, "answer": a[:HISTORY_ANSWER_CHARS]})
    return out


def tidy_rewrite(text: str, question: str, max_chars: int) -> str:
    line = next((x.strip() for x in text.splitlines() if x.strip()), "")
    if line.lower().startswith("standalone question:"):
        line = line.split(":", 1)[1].strip()
    line = line.strip("\"'` ")
    return line if 0 < len(line) <= max_chars else question


def rewrite(
    question: str,
    history: Sequence[Mapping[str, str]],
    stack: str,
    *,
    llm: BaseChatModel,
    params: dict[str, Any],
    prompts: PromptSet,
    max_chars: int,
) -> FollowUp | None:
    if not history:
        return None
    usage: dict[str, Any] = {}

    def keep_usage(message: Any) -> Any:
        usage.update(message.response_metadata.get("usage") or {})
        return message

    chain = (
        prompts.rewrite_prompt | llm.bind(**params) | RunnableLambda(keep_usage) | StrOutputParser()
    )
    text = chain.invoke(prompts.rewrite_request(question, history, stack))
    standalone = tidy_rewrite(text, question, max_chars)
    return FollowUp(asked=question, standalone=standalone, turns=len(history), usage=usage)
