"""Relevance scores from a /v1/rerank endpoint (vLLM; the Jina/Cohere request format)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import httpx

from robodocs.llm.clients.http import HttpModelClient
from robodocs.llm.clients.rerank_fit import is_length_error, shorter_pairs
from robodocs.llm.clients.templates import PLAIN_RERANK, RerankTemplate
from robodocs.llm.errors import ModelServerResponseError
from robodocs.llm.settings import EndpointSettings

PATH = "/v1/rerank"


class HttpReranker(HttpModelClient):
    def __init__(
        self,
        settings: EndpointSettings,
        *,
        template: RerankTemplate = PLAIN_RERANK,
        instruction: str = "",
        batch_size: int = 32,
        max_document_chars: int = 0,
        max_input_tokens: int = 2048,
        chars_per_token: float = 2.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        super().__init__(settings, transport=transport)
        self.template = template
        self.instruction = instruction
        self.batch_size = batch_size
        self.max_document_chars = max_document_chars
        self.max_input_tokens = max_input_tokens
        self.chars_per_token = chars_per_token

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        return self._in_batches(documents, self.batch_size, lambda batch: self._score(query, batch))

    def _score(self, query: str, documents: list[str]) -> list[float]:
        if not documents:
            return []
        cut = self.max_document_chars or None
        documents = [d[:cut] for d in documents]
        try:
            answer = self._post(query, documents)
        except ModelServerResponseError as e:
            if not self._too_long(e):
                raise
            return [self._score_one(query, d, e) for d in documents]
        return self._scores(answer, len(documents))

    def _too_long(self, error: ModelServerResponseError) -> bool:
        return (
            self.max_input_tokens > 0 and error.status_code == 400 and is_length_error(str(error))
        )

    def _post(self, query: str, documents: list[str]) -> Any:
        body = {
            "model": self.settings.served_name,
            "query": self.template.format_query(query, self.instruction),
            "documents": [self.template.format_document(d) for d in documents],
            "top_n": len(documents),
        }
        return self._http.post_json(PATH, body)

    def _score_one(self, query: str, document: str, refused: ModelServerResponseError) -> float:
        pairs = [(query, document)]
        pairs += shorter_pairs(query, document, int(self.max_input_tokens * self.chars_per_token))
        error = refused
        for q, d in pairs:
            try:
                return self._scores(self._post(q, [d]), 1)[0]
            except ModelServerResponseError as e:
                if not self._too_long(e):
                    raise
                error = e
        raise error

    def _scores(self, answer: Any, count: int) -> list[float]:
        documents = range(count)
        url = self._http.url(PATH)
        try:
            by_index = {int(r["index"]): float(r["relevance_score"]) for r in answer["results"]}
        except (KeyError, TypeError, ValueError) as e:
            raise ModelServerResponseError(
                f"rerank answer has an unexpected shape ({type(e).__name__}: {e})", url=url
            ) from e
        if sorted(by_index) != list(documents):
            raise ModelServerResponseError(
                f"asked to score {count} documents, got indexes {sorted(by_index)}",
                url=url,
            )
        if not all(math.isfinite(s) for s in by_index.values()):
            raise ModelServerResponseError("rerank answer has a score that is not finite", url=url)
        return [by_index[i] for i in documents]
