"""From an AskRequest to the pipeline call, and from its answer to the reply."""

import secrets
from dataclasses import dataclass, field
from typing import Any

from robodocs import logs as obs
from robodocs.llm import catalog as models
from robodocs.rag.checks import guard
from robodocs.rag.generation import debuglog
from robodocs.rag.options import AskOptions
from robodocs.server.ask.schemas import AskRequest, RetrieveRequest
from robodocs.server.auth.service import Caller
from robodocs.server.chats.service import ChatService
from robodocs.server.common import render
from robodocs.server.common.errors import ApiError
from robodocs.server.common.schemas import ErrorCode
from robodocs.server.common.state import AppState
from robodocs.server.site.service import MIN_MAX_TOKENS, TEMPERATURE_RANGE, IndexView

LLM_ASLEEP = (
    "The language model is not running. "
    "Ask the operator to run deploy/robodocs start llm; it takes 1 to 2 minutes."
)
SOURCE_FIELDS = ("n", "title", "url", "version")
RETRIEVAL_FIELDS = ("best_rerank", "source_tokens", "prompt", "top_k")
VERIFY_FIELDS = ("citations", "valid_citations", "invalid_citations", "identifiers", "not_verified")
TITLE_CHARS = 60


@dataclass
class Question:
    text: str
    search: str
    stack: str
    options: AskOptions
    history: list[dict[str, str]]
    chat_id: int | None
    asked: dict[str, Any]
    log: dict[str, Any] = field(default_factory=dict)

    @property
    def debug(self) -> bool:
        return self.options.debug

    def engine_args(self) -> dict[str, Any]:
        return {"stack": self.stack, "history": self.history}


def _clean(text: str, limit: int, name: str, allow_empty: bool = False) -> str:
    try:
        return guard.clean_text(text, limit, name, allow_empty)
    except guard.Rejected as error:
        raise ApiError(error.status, str(error)) from None


def top_k_for(state: AppState, body: RetrieveRequest) -> int | None:
    top_k = body.rag.top_k
    high = state.settings.rag.max_top_k
    if top_k is not None and not 1 <= top_k <= high:
        raise ApiError(400, f"'rag.top_k' must be between 1 and {high}")
    return top_k


def generation_for(state: AppState, body: AskRequest) -> tuple[dict[str, Any], bool]:
    sent, out = body.generation, {}
    if sent.model is not None:
        found = models.find(sent.model)
        if not found:
            raise ApiError(400, "'generation.model' must be a running model (see /api/settings)")
        out.update(model=found["served"], url=found["url"])
    if sent.temperature is not None:
        low, high = TEMPERATURE_RANGE
        if not low <= sent.temperature <= high:
            raise ApiError(400, f"'generation.temperature' must be between {low} and {high}")
        out["temperature"] = sent.temperature
    if sent.max_tokens is not None:
        high = state.settings.generation.thinking_max_tokens
        if not MIN_MAX_TOKENS <= sent.max_tokens <= high:
            raise ApiError(
                400, f"'generation.max_tokens' must be between {MIN_MAX_TOKENS} and {high}"
            )
        out["max_tokens"] = sent.max_tokens
    thinking = bool(sent.thinking) if sent.thinking is not None else False
    return out, thinking


def check_retrieve(state: AppState, view: IndexView, body: RetrieveRequest) -> tuple[str, str]:
    question = _clean(body.question, state.settings.limits.max_question_chars, "question")
    try:
        stack = view.check_stack(_clean(body.stack, 200, "stack", allow_empty=True))
    except ValueError as error:
        raise ApiError(400, str(error)) from None
    return question, stack


def check_ask(state: AppState, view: IndexView, body: AskRequest) -> Question:
    limits = state.settings.limits
    limit, name = (
        (limits.max_log_chars, "log") if body.debug else (limits.max_question_chars, "question")
    )
    text = _clean(body.question, limit, name)
    try:
        stack = view.check_stack(_clean(body.stack, 200, "stack", allow_empty=True))
    except ValueError as error:
        raise ApiError(400, str(error)) from None
    generation, thinking = generation_for(state, body)
    options = AskOptions(
        use_docs=body.rag.rag is not False,
        top_k=top_k_for(state, body),
        thinking=thinking,
        debug=body.debug,
        generation=generation,
    )
    history = [] if body.debug else [turn.model_dump() for turn in body.history]
    search = debuglog.search_query(text) if body.debug else text
    question = Question(
        text=text,
        search=search,
        stack=stack,
        options=options,
        history=[
            {
                "question": _clean(t["question"], limits.max_question_chars, "history question"),
                "answer": _clean(t["answer"], 10**9, "history answer", allow_empty=True),
            }
            for t in history
        ],
        chat_id=body.chat_id,
        asked={
            "stack": stack,
            "rag": body.rag.model_dump(exclude_none=True),
            "generation": body.generation.model_dump(exclude_none=True),
        },
    )
    question.log = {
        "question": search,
        "stack": stack,
        **({"debug": True, "log_chars": len(text)} if body.debug else {}),
    }
    return question


def require_model_server(state: AppState) -> None:
    if not state.model_server.reachable():
        raise ApiError(503, LLM_ASLEEP, ErrorCode.llm_unavailable)


def finish(state: AppState, answer: dict[str, Any], question: Question, model: str) -> None:
    answer["answer_html"] = render.to_html(answer["answer"], "a" if answer.get("rag") else None)
    answer["answer_id"] = secrets.token_hex(8)
    state.answer_ids.add(answer["answer_id"])
    ms = dict(answer.get("ms") or {})
    ms["total"] = sum(ms.get(s, 0) for s in ("rewrite", "retrieve", "rerank", "llm"))
    answer["ms"] = ms
    usage = answer.get("usage") or {}
    followup = answer.get("followup")
    state.metrics.answer(answer.get("finish_reason"), usage, ms, followup and followup["usage"])
    fields = question.log
    retrieval = answer.get("retrieval") or {}
    fields.update(
        answer_id=answer["answer_id"],
        rag=answer.get("rag"),
        finish_reason=answer.get("finish_reason"),
        stage_ms=ms,
        prompt_tokens=usage.get("prompt_tokens"),
        completion_tokens=usage.get("completion_tokens"),
        prompt=retrieval.get("prompt"),
        best_rerank=retrieval.get("best_rerank"),
        hits=[
            {
                "n": h.get("n"),
                "id": h.get("id"),
                "source": h.get("source"),
                "score": h.get("score"),
                "rerank": h.get("rerank_score"),
            }
            for h in answer.get("hits") or []
        ],
        cited=(answer.get("verify") or {}).get("valid_citations"),
    )
    if answer.get("debug"):
        fields.update(debug_sections=answer["debug"].get("sections"))
    if followup:
        fields.update(
            standalone=followup["standalone"],
            history_turns=followup["turns"],
            rewrite_prompt_tokens=followup["usage"].get("prompt_tokens"),
            rewrite_completion_tokens=followup["usage"].get("completion_tokens"),
        )
    logging = state.settings.logging
    if logging.query_log_on:
        obs.query_log(
            logging.query_log,
            **fields,
            thinking=answer.get("thinking"),
            model=model,
            running=state.gate.running,
        )


def chat_title(question: Question) -> str:
    if not question.debug:
        return question.text
    title = f"Error log: {question.search}"
    return title if len(title) <= TITLE_CHARS else title[: TITLE_CHARS - 1] + "…"


def turn_meta(question: Question, answer: dict[str, Any], status: str, model: str, error=None):
    meta = {
        "status": status,
        "asked": question.asked,
        "debug": question.debug,
        "rag": answer.get("rag"),
        "model": model,
    }
    if error:
        meta["error"] = error
    if status == "done":
        followup, verify = answer.get("followup"), answer.get("verify")
        retrieval = answer.get("retrieval") or {}
        meta["result"] = {
            "answer_id": answer.get("answer_id"),
            "finish_reason": answer.get("finish_reason"),
            "stack": answer.get("stack"),
            "thinking": answer.get("thinking"),
            "debug": answer.get("debug"),
            "followup": {"standalone": followup["standalone"]} if followup else None,
            "retrieval": {key: retrieval[key] for key in RETRIEVAL_FIELDS if key in retrieval},
            "verify": {key: verify.get(key) for key in VERIFY_FIELDS} if verify else None,
            "ms": answer.get("ms"),
            "usage": answer.get("usage"),
        }
    return meta


def open_chat(state: AppState, caller: Caller | None, question: Question) -> int | None:
    if caller is None:
        return None
    with state.accounts.scope() as db:
        chat_id = ChatService(db, caller.id).open(question.chat_id, chat_title(question))
    if chat_id is not None:
        question.chat_id = chat_id
    return chat_id


def save_turn(
    state: AppState,
    caller: Caller | None,
    question: Question,
    answer: dict[str, Any],
    model: str,
    status: str = "done",
    error: str | None = None,
) -> int | None:
    if caller is None:
        return None
    sources = [{key: hit.get(key) for key in SOURCE_FIELDS} for hit in answer.get("hits") or []]
    with state.accounts.scope() as db:
        return ChatService(db, caller.id).save_turn(
            question.chat_id,
            chat_title(question),
            question.text,
            answer.get("answer", ""),
            sources,
            turn_meta(question, answer, status, model, error),
        )
