"""Endpoints of health, metrics and the site's read-only data."""

import json
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from robodocs.rag.retrieval import stack_hint
from robodocs.server.ask.service import _clean
from robodocs.server.common.deps import OPS, SIGNED_IN, StateDep
from robodocs.server.common.errors import ApiError
from robodocs.server.site import metrics as ops_metrics
from robodocs.server.site import schemas
from robodocs.server.site.service import IndexView

Offset = Annotated[int, Query(ge=0)]

Limit = Annotated[int, Query(ge=1, le=200)]

Window = Annotated[schemas.MetricsWindow, Query()]

system = APIRouter(tags=["system"])

router = APIRouter(prefix="/api", tags=["info"])


def _view(request: Request) -> IndexView:
    return request.app.state.view


@system.get("/health", response_model=schemas.Health, responses={503: {"model": schemas.Health}})
def get_health(request: Request, state: StateDep):
    view = _view(request)
    index_ok, llm_ok = view.index_ok(), state.model_server.reachable()
    body = {
        "status": "ok" if index_ok and llm_ok else "down",
        "index": index_ok,
        "llm": llm_ok,
        "chunks": len(view.chunks),
        "auth_mode": "accounts" if state.accounts_mode else "code",
        "signup": state.accounts_mode and state.settings.auth.signup,
    }
    return JSONResponse(body, 200 if index_ok and llm_ok else 503)


def _snapshot(state, window: schemas.MetricsWindow) -> dict:
    logging = state.settings.logging
    return ops_metrics.snapshot(
        window.value, request_log=logging.request_log, query_log=logging.query_log
    )


@system.get("/metrics", response_class=PlainTextResponse, dependencies=OPS)
def get_prometheus_metrics(
    request: Request, state: StateDep, window: Window = schemas.MetricsWindow.day
):
    gate = state.gate
    gauges = {"chunks": len(_view(request).chunks), "running": gate.running, "queued": gate.queued}
    text = state.metrics.text(gauges) + ops_metrics.prometheus(_snapshot(state, window))
    return PlainTextResponse(text, media_type="text/plain; version=0.0.4; charset=utf-8")


@router.get("/settings", response_model=schemas.Settings, dependencies=SIGNED_IN)
def get_settings(request: Request):
    return _view(request).settings_reply()


@router.get("/stats", response_model=schemas.Stats)
def get_stats(request: Request):
    return _view(request).stats()


@router.get("/examples", response_model=schemas.Examples)
def get_examples(state: StateDep):
    return json.loads(state.settings.paths.examples_file.read_text())


@router.get("/chunks", response_model=schemas.ChunkPage)
def list_chunks(
    request: Request,
    q: str = "",
    source: Annotated[str, Query()] = "",
    offset: Offset = 0,
    limit: Limit = 50,
):
    return _view(request).browse(q, source, offset, limit)


@router.get("/stack-hint", response_model=schemas.StackHint, dependencies=SIGNED_IN)
def get_stack_hint(request: Request, q: Annotated[str, Query(min_length=1)], stack: str = ""):
    view = _view(request)
    question = _clean(q, view.settings.limits.max_question_chars, "q")
    try:
        current = view.check_stack(_clean(stack, 200, "stack", allow_empty=True))
    except ValueError as error:
        raise ApiError(400, str(error)) from None
    return {"stack": stack_hint.propose(question, current, view.hint_choices)}


@router.get("/ops-metrics", response_model=schemas.OpsMetrics, dependencies=OPS)
def get_ops_metrics(state: StateDep, window: Window = schemas.MetricsWindow.day):
    return _snapshot(state, window)
