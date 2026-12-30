"""Saved conversations of a signed-in user."""

import json
import time
from collections.abc import Callable, Sequence
from typing import Any

from sqlalchemy.orm import Session

from robodocs.server.common.exceptions import NotFound
from robodocs.storage.sql.models import Chat, Message
from robodocs.storage.sql.repositories.chats import ChatRepository

TITLE_CHARS = 80


class ChatService:
    def __init__(self, session: Session, user_id: int, clock: Callable[[], float] = time.time):
        self.chats = ChatRepository(session)
        self.user_id = user_id
        self.clock = clock

    def all(self) -> Sequence[Chat]:
        return self.chats.all(self.user_id)

    def create(self, title: str) -> Chat:
        return self.chats.create(self.user_id, title, self.clock())

    def get(self, chat_id: int) -> tuple[Chat, Sequence[Message]]:
        chat = self._own(chat_id)
        return chat, self.chats.messages(chat.id)

    def delete(self, chat_id: int) -> None:
        self.chats.delete(self._own(chat_id))

    def open(self, chat_id: int | None, title: str) -> int | None:
        if chat_id is None:
            return self.create(title[:TITLE_CHARS]).id
        chat = self.chats.get(self.user_id, chat_id)
        return chat.id if chat is not None else None

    def save_turn(
        self,
        chat_id: int | None,
        title: str,
        question: str,
        answer: str,
        sources: list[dict[str, Any]] | None,
        meta: dict[str, Any],
    ) -> int | None:
        chat_id = self.open(chat_id, title)
        if chat_id is None:
            return None
        chat = self.chats.get(self.user_id, chat_id)
        now = self.clock()
        self.chats.add_message(chat, Message(role="user", content=question, created=now))
        self.chats.add_message(
            chat,
            Message(
                role="assistant",
                content=answer,
                created=now,
                sources_json=json.dumps(sources) if sources is not None else None,
                meta_json=json.dumps(meta),
            ),
        )
        return chat_id

    def _own(self, chat_id: int) -> Chat:
        chat = self.chats.get(self.user_id, chat_id)
        if chat is None:
            raise NotFound("chat not found")
        return chat
