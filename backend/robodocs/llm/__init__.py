"""Clients for the three models: embedder, reranker and chat model."""

from robodocs.llm.clients.chat import HttpChatModel
from robodocs.llm.clients.embedder import HttpEmbedder
from robodocs.llm.clients.fakes import FakeChatModel, FakeEmbedder, FakeReranker
from robodocs.llm.clients.reranker import HttpReranker
from robodocs.llm.errors import (
    ModelServerError,
    ModelServerResponseError,
    ModelServerUnavailable,
)
from robodocs.llm.factory import ModelClients, build_model_clients
from robodocs.llm.protocols import (
    ChatModel,
    Done,
    Embedder,
    ModelClient,
    Reranker,
    Token,
)
from robodocs.llm.settings import EndpointSettings, ModelSettings

__all__ = [
    "ChatModel",
    "Done",
    "Embedder",
    "EndpointSettings",
    "FakeChatModel",
    "FakeEmbedder",
    "FakeReranker",
    "HttpChatModel",
    "HttpEmbedder",
    "HttpReranker",
    "ModelClient",
    "ModelClients",
    "ModelServerError",
    "ModelServerResponseError",
    "ModelServerUnavailable",
    "ModelSettings",
    "Reranker",
    "Token",
    "build_model_clients",
]
