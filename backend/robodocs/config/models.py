"""Settings of the model servers and of the LLM call."""

from __future__ import annotations

from typing import Literal

from pydantic import (
    Field,
    SecretStr,
    model_validator,
)
from pydantic_settings import SettingsConfigDict

from robodocs.config.base import ENV_PREFIX, CommaList, HttpUrl, SettingsGroup


class LlmSettings(SettingsGroup):
    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX + "LLM_")

    url: HttpUrl = "http://127.0.0.1:8000/v1/chat/completions"
    endpoints: CommaList = ()
    name: str = "qwen"
    real_name: str = "Qwen/Qwen3.5-9B"
    api_key: SecretStr = SecretStr("")

    @property
    def all_endpoints(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((self.url, *self.endpoints)))


class GenerationSettings(SettingsGroup):
    max_tokens: int = Field(1024, ge=16)
    thinking_max_tokens: int = Field(8192, ge=16)
    thinking_temperature: float = Field(1.0, ge=0.0, le=2.0)
    thinking_presence_penalty: float = Field(0.0, ge=-2.0, le=2.0)
    thinking_timeout_s: float = Field(600, gt=0)
    temperature: float = Field(0.0, ge=0.0, le=2.0)
    seed: int = 0
    rewrite_max_tokens: int = Field(128, ge=16)

    @model_validator(mode="after")
    def _caps_in_order(self) -> GenerationSettings:
        if self.thinking_max_tokens < self.max_tokens:
            raise ValueError("RAG_THINKING_MAX_TOKENS must be at least RAG_MAX_TOKENS")
        return self


class SafetySettings(SettingsGroup):
    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX + "SAFETY_")

    enabled: bool = False
    url: HttpUrl = "http://127.0.0.1:8003"
    name: str = "qwen-guard"
    real_name: str = "Qwen/Qwen3Guard-Gen-0.6B"
    block_controversial: bool = False
    timeout_s: float = Field(5.0, gt=0)
    rules: bool = True
    passage_rules: bool = True
    output_check: bool = False


class ModelSettings(SettingsGroup):
    embed_model: str = "Qwen/Qwen3-Embedding-0.6B"
    embed_revision: str = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
    rerank_model: str = Field("Qwen/Qwen3-Reranker-0.6B")
    rerank_dtype: Literal["bfloat16", "float16", "float32"] = "bfloat16"
