"""Endpoints of questions and answers: retrieve, ask, stream, compare, rating, pages."""

import itertools
import json
from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import iterate_in_threadpool

from robodocs import logs as obs
from robodocs.llm import catalog as models
from robodocs.server.ask import schemas
from robodocs.server.ask import service as answers
from robodocs.server.ask.engine import as_dict
from robodocs.server.common import links
from robodocs.server.common.deps import (
    SIGNED_IN,
    WRITES,
    SignedInDep,
    StateDep,
    limit_questions,
    limit_requests,
)
from robodocs.server.common.errors import ApiError
from robodocs.server.common.schemas import ErrorCode
from robodocs.server.common.state import AppState

router = APIRouter(prefix="/api", tags=["ask"], dependencies=WRITES)
pages_router = APIRouter(prefix="/api", tags=["ask"], dependencies=SIGNED_IN)


class NDJSONResponse(StreamingResponse):
    media_type = "application/x-ndjson"


def _view(request: Request):
    return request.app.state.view


def _log(request: Request, fields: dict[str, Any]) -> None:
    request.state.log_fields.update(fields)


def _model(question: answers.Question) -> str:
    return question.asked["generation"].get("model") or models.default()


def _engine_error(state: AppState, request: Request, error: Exception) -> ApiError:
    status, kind, message = obs.explain(error)
    state.metrics.error(kind)
    _log(request, {"error_kind": kind, "error": f"{type(error).__name__}: {error}"})
    code = ErrorCode.llm_unavailable if kind == "llm_down" else None
    return ApiError(status, message, code, kind)


@router.post(
    "/retrieve", response_model=schemas.RetrieveResponse, dependencies=[Depends(limit_requests)]
)
def retrieve(body: schemas.RetrieveRequest, request: Request, state: StateDep):
    question, stack = answers.check_retrieve(state, _view(request), body)
    top_k = answers.top_k_for(state, body)
    _log(request, {"question": question, "stack": stack})
    with state.gate:
        try:
            found = state.engine.retrieve(question, stack=stack, top_k=top_k)
        except Exception as error:
            raise _engine_error(state, request, error) from None
    hits = [as_dict(hit) for hit in found.sources]
    links.fix_hits(hits)
    return {"hits": hits, "retrieval": found.info(state.prompt_version)}


def _event(value: Any) -> dict[str, Any]:
    event = as_dict(value)
    if "retrieval" in event:
        event["retrieval"] = event["retrieval"] or None
    return links.fix_event(event)


def _answer(state: AppState, request: Request, question: answers.Question) -> dict[str, Any]:
    try:
        result = _event(
            state.engine.answer(question.text, question.options, **question.engine_args())
        )
    except Exception as error:
        raise _engine_error(state, request, error) from None
    answers.finish(state, result, question, _model(question))
    return result


@router.post("/ask", response_model=schemas.AnswerResponse, dependencies=[Depends(limit_questions)])
def ask_question(body: schemas.AskRequest, request: Request, state: StateDep, caller: SignedInDep):
    question = answers.check_ask(state, _view(request), body)
    _log(request, question.log)
    answers.require_model_server(state)
    with state.gate:
        result = _answer(state, request, question)
    chat_id = answers.save_turn(state, caller, question, result, _model(question))
    if chat_id is not None:
        result["chat_id"] = chat_id
    return result


@router.post(
    "/ask/stream",
    response_class=NDJSONResponse,
    responses={200: {"model": schemas.StreamEvent, "description": "One StreamEvent per line."}},
    dependencies=[Depends(limit_questions)],
)
def ask_stream(body: schemas.AskRequest, request: Request, state: StateDep, caller: SignedInDep):
    question = answers.check_ask(state, _view(request), body)
    _log(request, question.log)
    answers.require_model_server(state)
    state.gate.__enter__()
    stream = state.engine.stream(question.text, question.options, **question.engine_args())
    try:
        # An error before the first event is a normal error reply; after it, the last line.
        first = next(stream)
    except BaseException as error:
        stream.close()
        state.gate.__exit__(None, None, None)
        if isinstance(error, StopIteration):
            raise _engine_error(state, request, RuntimeError("empty answer stream")) from None
        if isinstance(error, Exception):
            raise _engine_error(state, request, error) from None
        raise
    events = _stream_events(state, request, question, caller, first, stream)
    return NDJSONResponse(_released(state, events), headers={"X-Accel-Buffering": "no"})


async def _released(state: AppState, events: Iterator[bytes]):
    try:
        async for line in iterate_in_threadpool(events):
            yield line
    finally:
        events.close()
        state.gate.__exit__(None, None, None)


def _stream_events(
    state: AppState,
    request: Request,
    question: answers.Question,
    caller,
    first: Any,
    stream: Iterator[Any],
) -> Iterator[bytes]:
    model = _model(question)
    partial, saved = None, False
    try:
        for event in itertools.chain([first], stream):
            event = _event(event)
            if event["event"] == "sources":
                partial = {"rag": event.get("rag"), "hits": event.get("hits"), "pieces": []}
                chat_id = answers.open_chat(state, caller, question)
                if chat_id is not None:
                    event["chat_id"] = chat_id
            elif event["event"] == "token" and partial is not None:
                partial["pieces"].append(event["text"])
            elif event["event"] == "done":
                answers.finish(state, event, question, model)
                saved = True
                chat_id = answers.save_turn(state, caller, question, event, model)
                if chat_id is not None:
                    event["chat_id"] = chat_id
            yield _line(event)
    except GeneratorExit:
        if partial is not None and not saved:
            _save_partial(state, caller, question, partial, model, "stopped")
        _log(request, {"error_kind": "client_gone"})
        raise
    except Exception as error:
        status, kind, message = obs.explain(error)
        state.metrics.error(kind)
        _log(request, {"error_kind": kind, "error": f"{type(error).__name__}: {error}"})
        if partial is not None and not saved:
            _save_partial(state, caller, question, partial, model, "error", message)
        code = ErrorCode.llm_unavailable.value if kind == "llm_down" else None
        yield _line({"event": "error", "error": message, "kind": kind, "code": code})
    finally:
        stream.close()


def _save_partial(state, caller, question, partial, model, status, error=None) -> None:
    answer = {**partial, "answer": "".join(partial["pieces"])}
    answers.save_turn(state, caller, question, answer, model, status, error)


def _line(event: dict[str, Any]) -> bytes:
    if event.get("event") == "error" and event.get("code") is None:
        event.pop("code", None)
    return (json.dumps(event, default=str) + "\n").encode()


@router.post(
    "/ask/compare", response_model=schemas.CompareResponse, dependencies=[Depends(limit_questions)]
)
def ask_compare(body: schemas.AskRequest, request: Request, state: StateDep):
    question = answers.check_ask(state, _view(request), body)
    _log(request, question.log)
    answers.require_model_server(state)
    replies = {}
    with state.gate:
        for key, use_docs in (("rag", True), ("no_rag", False)):
            options = question.options.replace(use_docs=use_docs)
            copy = answers.Question(
                **{**question.__dict__, "options": options, "log": dict(question.log)}
            )
            replies[key] = _answer(state, request, copy)
    return replies


@router.post(
    "/answers/{answer_id}/rating",
    response_model=schemas.RatingResponse,
    dependencies=[Depends(limit_requests)],
)
def rate_answer(
    answer_id: Annotated[str, Path(min_length=1)],
    body: schemas.RatingRequest,
    request: Request,
    state: StateDep,
):
    if answer_id not in state.answer_ids:
        raise ApiError(
            404, "unknown answer_id (answers from before a server restart cannot be rated)"
        )
    comment = answers._clean(body.comment, 500, "comment", allow_empty=True)
    _log(request, {"answer_id": answer_id, "rating": body.rating.value})
    state.metrics.rating(body.rating.value)
    logging = state.settings.logging
    if logging.query_log_on:
        obs.query_log(
            logging.query_log,
            event="rating",
            answer_id=answer_id,
            rating=body.rating.value,
            comment=comment,
        )
    return {"answer_id": answer_id, "rating": body.rating}


@pages_router.get("/pages/{page_id}", response_model=schemas.PageText)
def get_page(page_id: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,64}$")], state: StateDep):
    page = state.engine.page(page_id)
    if page is None:
        raise ApiError(404, "unknown page")
    return page
