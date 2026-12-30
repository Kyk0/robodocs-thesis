"""Embeddings from an OpenAI-compatible /v1/embeddings endpoint (vLLM with "--runner pooling")."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import httpx

from robodocs.llm.clients.http import HttpModelClient
from robodocs.llm.errors import ModelServerResponseError
from robodocs.llm.settings import EndpointSettings

PATH = "/v1/embeddings"


class HttpEmbedder(HttpModelClient):
    def __init__(
        self,
        settings: EndpointSettings,
        *,
        query_instruction: str = "",
        batch_size: int = 64,
        max_tokens: int = 0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        super().__init__(settings, transport=transport)
        self.query_instruction = query_instruction
        self.batch_size = batch_size
        self.max_tokens = max_tokens

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return self._in_batches(texts, self.batch_size, self._embed)

    def embed_query(self, text: str) -> list[float]:
        return self._embed([self.query_instruction + text])[0]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        body: dict[str, Any] = {
            "model": self.settings.served_name,
            "input": texts,
            "encoding_format": "float",
        }
        if self.max_tokens:
            # "right" cuts the end, so the instruction at the start of a query stays.
            body.update(truncate_prompt_tokens=self.max_tokens, truncation_side="right")
        answer = self._http.post_json(PATH, body)
        try:
            items = sorted(answer["data"], key=lambda item: item["index"])
            vectors = [[float(x) for x in item["embedding"]] for item in items]
        except (KeyError, TypeError, ValueError) as e:
            raise ModelServerResponseError(
                f"embeddings answer has an unexpected shape ({type(e).__name__}: {e})",
                url=self._http.url(PATH),
            ) from e
        if len(vectors) != len(texts):
            raise ModelServerResponseError(
                f"asked for {len(texts)} embeddings, got {len(vectors)}", url=self._http.url(PATH)
            )
        return [_normalised(v) for v in vectors]


def _normalised(vector: list[float]) -> list[float]:
    norm = math.sqrt(math.fsum(x * x for x in vector))
    return [x / norm for x in vector] if norm else vector
