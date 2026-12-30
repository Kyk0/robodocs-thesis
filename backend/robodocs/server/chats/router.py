"""Endpoints of the signed-in user's saved chats (/api/chats)."""

import json
from typing import Annotated

from fastapi import APIRouter, Path

from robodocs.server.chats import schemas
from robodocs.server.chats.service import ChatService
from robodocs.server.common import render
from robodocs.server.common import schemas as common
from robodocs.server.common.deps import (
    ACCOUNT,
    ACCOUNT_WRITES,
    AccountDep,
    StateDep,
)

router = APIRouter(prefix="/api/chats", tags=["chats"])

ChatId = Annotated[int, Path(ge=1)]


@router.get("", response_model=schemas.ChatList, dependencies=ACCOUNT)
def list_chats(caller: AccountDep, state: StateDep):
    with state.accounts.scope() as db:
        rows = ChatService(db, caller.id).all()
        return {"chats": [_summary(c) for c in rows]}


@router.post("", response_model=schemas.ChatCreated, status_code=201, dependencies=ACCOUNT_WRITES)
def create_chat(body: schemas.ChatCreateRequest, caller: AccountDep, state: StateDep):
    with state.accounts.scope() as db:
        chat = ChatService(db, caller.id).create(body.title)
        return {"id": chat.id, "title": chat.title}


@router.get("/{chat_id}", response_model=schemas.ChatDetail, dependencies=ACCOUNT)
def get_chat(chat_id: ChatId, caller: AccountDep, state: StateDep):
    with state.accounts.scope() as db:
        chat, messages = ChatService(db, caller.id).get(chat_id)
        out = _summary(chat)
        out["messages"] = []
        for m in messages:
            sources = json.loads(m.sources_json) if m.sources_json else None
            item = {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "created": m.created,
                "sources": sources,
                "meta": json.loads(m.meta_json) if m.meta_json else None,
            }
            if m.role == "assistant":
                item["answer_html"] = render.to_html(m.content, "a" if sources else None)
            out["messages"].append(item)
        return out


@router.delete("/{chat_id}", response_model=common.Ok, dependencies=ACCOUNT_WRITES)
def delete_chat(chat_id: ChatId, caller: AccountDep, state: StateDep):
    with state.accounts.scope() as db:
        ChatService(db, caller.id).delete(chat_id)
    return {"ok": True}


def _summary(chat) -> dict:
    return {"id": chat.id, "title": chat.title, "created": chat.created, "updated": chat.updated}
