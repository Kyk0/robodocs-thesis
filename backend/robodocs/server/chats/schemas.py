"""Saved chats of the signed-in user (accounts mode). Times are Unix seconds, as stored."""

from typing import Any, Literal

from pydantic import Field

from robodocs.server.common.schemas import Reply, Schema


class ChatSummary(Reply):
    id: int
    title: str
    created: float
    updated: float


class ChatList(Reply):
    chats: list[ChatSummary]


class ChatCreateRequest(Schema):
    title: str = Field("New chat", max_length=200)


class ChatCreated(Reply):
    id: int
    title: str


class StoredSource(Reply):
    n: int
    title: str
    url: str
    version: str | None = None


class StoredMessage(Reply):
    id: int
    role: Literal["user", "assistant"]
    content: str
    created: float
    sources: list[StoredSource] | None = None
    meta: dict[str, Any] | None = None
    answer_html: str | None = None


class ChatDetail(ChatSummary):
    messages: list[StoredMessage]
