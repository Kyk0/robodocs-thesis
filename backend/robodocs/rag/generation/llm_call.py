"""How the LLM is called: the request fields of one call, and which chat model serves it."""

from __future__ import annotations

import dataclasses
from typing import Any

from robodocs.config import GenerationSettings
from robodocs.llm import ChatModel, HttpChatModel
from robodocs.llm.langchain_chat import ClientChatModel
from robodocs.rag.options import AskOptions

CHAT_PATH = "/v1/chat/completions"
THINKING_SAMPLING = {"top_p": 0.95, "top_k": 20, "min_p": 0.0, "repetition_penalty": 1.0}


def generation_params(settings: GenerationSettings, options: AskOptions) -> dict[str, Any]:
    params: dict[str, Any] = {
        "seed": settings.seed,
        "chat_template_kwargs": {"enable_thinking": options.thinking},
    }
    if options.thinking:
        params.update(
            THINKING_SAMPLING,
            temperature=settings.thinking_temperature,
            presence_penalty=settings.thinking_presence_penalty,
            max_tokens=settings.thinking_max_tokens,
        )
    else:
        params.update(temperature=settings.temperature, max_tokens=settings.max_tokens)
    sent = options.generation
    params.update({k: sent[k] for k in ("temperature", "max_tokens", "model") if k in sent})
    return params


class ChatModels:
    def __init__(self, client: ChatModel, thinking_timeout_s: float) -> None:
        self.client = client
        self.default = ClientChatModel(client=client)
        self.thinking_timeout_s = thinking_timeout_s
        self._made: dict[tuple[str, bool], ClientChatModel] = {}

    def for_request(self, url: str | None, thinking: bool) -> ClientChatModel:
        client = self.client
        if not isinstance(client, HttpChatModel):
            return self.default
        endpoint = client.settings
        base = url.removesuffix(CHAT_PATH) if url else endpoint.base_url
        if base == endpoint.base_url and not thinking:
            return self.default
        key = (base, thinking)
        if key not in self._made:
            deadline = self.thinking_timeout_s if thinking else endpoint.deadline_s
            changed = dataclasses.replace(endpoint, base_url=base, deadline_s=deadline)
            self._made[key] = ClientChatModel(
                client=HttpChatModel(changed, defaults=client.defaults)
            )
        return self._made[key]

    def close(self) -> None:
        for model in self._made.values():
            model.client.close()
