"""Queries for saved chats and their messages."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from robodocs.storage.sql.models import Chat, Message


class ChatRepository:
    def __init__(self, session: Session):
        self.session = session

    def all(self, user_id: int) -> Sequence[Chat]:
        return self.session.scalars(
            select(Chat).where(Chat.user_id == user_id).order_by(Chat.updated.desc(), Chat.id)
        ).all()

    def get(self, user_id: int, chat_id: int) -> Chat | None:
        return self.session.scalar(select(Chat).where(Chat.id == chat_id, Chat.user_id == user_id))

    def create(self, user_id: int, title: str, now: float) -> Chat:
        chat = Chat(user_id=user_id, title=title, created=now, updated=now)
        self.session.add(chat)
        self.session.flush()
        return chat

    def delete(self, chat: Chat) -> None:
        self.session.delete(chat)
        self.session.flush()

    def add_message(self, chat: Chat, message: Message) -> Message:
        message.chat_id = chat.id
        chat.updated = message.created
        self.session.add(message)
        self.session.flush()
        return message

    def messages(self, chat_id: int) -> Sequence[Message]:
        return self.session.scalars(
            select(Message).where(Message.chat_id == chat_id).order_by(Message.id)
        ).all()
