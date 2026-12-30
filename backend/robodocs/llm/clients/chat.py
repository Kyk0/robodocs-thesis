"""Chat answers from an OpenAI-compatible /v1/chat/completions endpoint (vLLM), streamed."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from typing import Any

import httpx
from httpx_sse import EventSource, ServerSentEvent, SSEError

from robodocs.llm.clients.http import HttpModelClient
from robodocs.llm.errors import ModelServerResponseError
from robodocs.llm.protocols import ChatEvent, Done, Message, Token, collect
from robodocs.llm.settings import EndpointSettings

PATH = "/v1/chat/completions"


class HttpChatModel(HttpModelClient):
    def __init__(
        self,
        settings: EndpointSettings,
        *,
        defaults: dict[str, Any] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        super().__init__(settings, transport=transport)
        self.defaults = dict(defaults or {})

    def stream(self, messages: Sequence[Message], **params: Any) -> Iterator[ChatEvent]:
        url = self._http.url(PATH)
        body = {
            "model": self.settings.served_name,
            **self.defaults,
            **params,
            "messages": [dict(m) for m in messages],
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        usage: dict[str, int] = {}
        finish: str | None = None
        reasoning_chars = 0
        with self._http.stream_post(PATH, body) as (response, deadline):
            for event in _events(response, url):
                if deadline.passed():
                    raise self._http.deadline_error(PATH)
                if event.data.strip() == "[DONE]":
                    break
                chunk = _chunk(event.data, url)
                usage = chunk.get("usage") or usage
                for choice in chunk.get("choices") or []:
                    delta = choice.get("delta") or {}
                    reasoning = delta.get("reasoning_content") or delta.get("reasoning") or ""
                    reasoning_chars += len(reasoning)
                    if delta.get("content"):
                        yield Token(delta["content"])
                    finish = choice.get("finish_reason") or finish
        yield Done(finish_reason=finish, usage=usage, reasoning_chars=reasoning_chars)

    def complete(self, messages: Sequence[Message], **params: Any) -> tuple[str, Done]:
        return collect(self.stream(messages, **params))


def _events(response: httpx.Response, url: str) -> Iterator[ServerSentEvent]:
    try:
        yield from EventSource(response).iter_sse()
    except SSEError as e:
        raise ModelServerResponseError(f"answer is not an event stream ({e})", url=url) from e


def _chunk(data: str, url: str) -> dict[str, Any]:
    try:
        chunk = json.loads(data)
    except ValueError as e:
        raise ModelServerResponseError(f"stream event is not JSON: {data[:200]!r}", url=url) from e
    if not isinstance(chunk, dict):
        raise ModelServerResponseError(f"stream event is not an object: {data[:200]!r}", url=url)
    # Current vLLM sends {"error": {...}}; older versions {"object": "error", "message": ...}.
    if "error" in chunk or chunk.get("object") == "error":
        detail = chunk.get("error") or chunk.get("message")
        raise ModelServerResponseError(
            f"model server reported an error mid-stream: {detail}", url=url
        )
    return chunk
