"""The chat client as a LangChain chat model."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from pydantic import ConfigDict

from robodocs.llm import ChatModel, Done, Token

ROLES = {"system": "system", "human": "user", "ai": "assistant"}


def to_openai(messages: Sequence[BaseMessage]) -> list[dict[str, str]]:
    return [{"role": ROLES[m.type], "content": str(m.content)} for m in messages]


def finish_metadata(done: Done) -> dict[str, Any]:
    return {
        "finish_reason": done.finish_reason,
        "usage": dict(done.usage),
        "reasoning_chars": done.reasoning_chars,
    }


class ClientChatModel(BaseChatModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    client: Any

    @property
    def _llm_type(self) -> str:
        return "robodocs-model-client"

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        client: ChatModel = self.client
        params = {**kwargs, **({"stop": stop} if stop else {})}
        for event in client.stream(to_openai(messages), **params):
            if isinstance(event, Token):
                chunk = ChatGenerationChunk(message=AIMessageChunk(content=event.text))
                if run_manager:
                    run_manager.on_llm_new_token(event.text, chunk=chunk)
                yield chunk
            else:
                meta = finish_metadata(event)
                yield ChatGenerationChunk(
                    message=AIMessageChunk(content="", response_metadata=meta),
                    generation_info=meta,
                )

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        client: ChatModel = self.client
        params = {**kwargs, **({"stop": stop} if stop else {})}
        text, done = client.complete(to_openai(messages), **params)
        meta = finish_metadata(done)
        message = AIMessage(content=text, response_metadata=meta)
        return ChatResult(generations=[ChatGeneration(message=message, generation_info=meta)])
