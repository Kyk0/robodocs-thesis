"""Build the three model clients from ModelSettings: HTTP clients or fakes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from robodocs.llm.clients.chat import HttpChatModel
from robodocs.llm.clients.embedder import HttpEmbedder
from robodocs.llm.clients.fakes import FakeChatModel, FakeEmbedder, FakeReranker
from robodocs.llm.clients.reranker import HttpReranker
from robodocs.llm.clients.templates import RERANK_TEMPLATES
from robodocs.llm.protocols import ChatModel, Embedder, Reranker
from robodocs.llm.settings import ModelSettings


@dataclass(frozen=True)
class ModelClients:
    embedder: Embedder
    reranker: Reranker
    chat: ChatModel

    def is_healthy(self) -> dict[str, bool]:
        return {
            "embed": self.embedder.is_healthy(),
            "rerank": self.reranker.is_healthy(),
            "llm": self.chat.is_healthy(),
        }

    def close(self) -> None:
        for client in (self.embedder, self.reranker, self.chat):
            client.close()


def build_model_clients(
    settings: ModelSettings | None = None,
    *,
    query_instruction: str = "",
    rerank_instruction: str = "",
    chat_defaults: dict[str, Any] | None = None,
) -> ModelClients:
    s = settings if settings is not None else ModelSettings.from_env()
    if s.backend == "fake":
        return ModelClients(
            embedder=FakeEmbedder(s.fake_embed_dimensions, query_instruction=query_instruction),
            reranker=FakeReranker(),
            chat=FakeChatModel(),
        )
    return ModelClients(
        embedder=HttpEmbedder(
            s.endpoint("embed"), query_instruction=query_instruction, max_tokens=s.embed_max_tokens
        ),
        reranker=HttpReranker(
            s.endpoint("rerank"),
            template=RERANK_TEMPLATES[s.rerank_template],
            instruction=rerank_instruction,
            max_document_chars=s.rerank_max_document_chars,
            max_input_tokens=s.rerank_max_input_tokens,
            chars_per_token=s.rerank_chars_per_token,
        ),
        chat=HttpChatModel(s.endpoint("llm"), defaults=chat_defaults),
    )
