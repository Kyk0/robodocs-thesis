"""Settings of the model servers, read from "ROBODOCS_MODELS_*" variables."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from robodocs.llm.clients.templates import RerankTemplateName

ENV_PREFIX = "ROBODOCS_MODELS_"
ServerName = Literal["embed", "rerank", "llm"]


@dataclass(frozen=True)
class EndpointSettings:
    base_url: str
    served_name: str
    api_key: str = field(default="", repr=False)
    # Longest wait for the next bytes, not for the whole answer.
    read_timeout_s: float = 10.0
    connect_timeout_s: float = 3.0
    # Longest time for the whole call, with retries and a streamed answer.
    deadline_s: float = 15.0
    retries: int = 2
    backoff_s: float = 0.5

    def __post_init__(self) -> None:
        if not self.base_url.startswith(("http://", "https://")):
            raise ValueError(f"base_url must start with http:// or https://, got {self.base_url!r}")
        if not self.served_name:
            raise ValueError("served_name must not be empty")
        if min(self.read_timeout_s, self.connect_timeout_s, self.deadline_s) <= 0:
            raise ValueError("timeouts and the deadline must be positive")
        if self.retries < 0 or self.backoff_s < 0:
            raise ValueError("retries and backoff_s must not be negative")
        object.__setattr__(self, "base_url", self.base_url.rstrip("/"))


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
        validate_default=True,
    )

    backend: Literal["http", "fake"] = "http"

    connect_timeout_s: float = Field(default=3.0, gt=0)
    retries: int = Field(default=2, ge=0)

    embed_base_url: str = ""
    embed_served_name: str = "qwen-embed"
    embed_api_key: SecretStr = SecretStr("")
    embed_read_timeout_s: float = Field(default=10.0, gt=0)
    embed_deadline_s: float = Field(default=15.0, gt=0)
    # The server cuts longer texts; 0 means no cut.
    embed_max_tokens: int = Field(default=8192, ge=0)

    rerank_base_url: str = ""
    rerank_served_name: str = "qwen-rerank"
    rerank_api_key: SecretStr = SecretStr("")
    rerank_read_timeout_s: float = Field(default=10.0, gt=0)
    rerank_deadline_s: float = Field(default=15.0, gt=0)
    rerank_template: RerankTemplateName = "qwen3"
    # Longer passages are cut before wrapping; 0 means no cut.
    rerank_max_document_chars: int = Field(default=4000, ge=0)
    # The --max-model-len of the server; a longer pair is cut to fit, 0 means never.
    rerank_max_input_tokens: int = Field(default=2048, ge=0)
    # Only for the first cut; code and digits need more tokens than text.
    rerank_chars_per_token: float = Field(default=2.0, gt=0)

    llm_base_url: str = ""
    llm_served_name: str = "qwen"
    llm_api_key: SecretStr = SecretStr("")
    llm_read_timeout_s: float = Field(default=30.0, gt=0)
    llm_deadline_s: float = Field(default=120.0, gt=0)

    fake_embed_dimensions: int = Field(default=1024, ge=2)

    @model_validator(mode="after")
    def _urls_for_http(self) -> ModelSettings:
        if self.backend == "http":
            missing = [
                f"{ENV_PREFIX}{name.upper()}_BASE_URL"
                for name in ("embed", "rerank", "llm")
                if not getattr(self, f"{name}_base_url")
            ]
            if missing:
                raise ValueError(f"backend is http, so set {', '.join(missing)}")
        return self

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> ModelSettings:
        try:
            return cls(_env_file=env_file)
        except ValidationError as e:
            problems = [
                f"{ENV_PREFIX}{str(err['loc'][0]).upper()}: {err['msg']}"
                if err["loc"]
                else err["msg"]
                for err in e.errors()
            ]
            raise ValueError(
                "model server settings: " + "; ".join(problems) + " (see docs/DEVELOPER_GUIDE.md)"
            ) from None

    def endpoint(self, name: ServerName) -> EndpointSettings:
        return EndpointSettings(
            base_url=getattr(self, f"{name}_base_url"),
            served_name=getattr(self, f"{name}_served_name"),
            api_key=getattr(self, f"{name}_api_key").get_secret_value(),
            read_timeout_s=getattr(self, f"{name}_read_timeout_s"),
            connect_timeout_s=self.connect_timeout_s,
            deadline_s=getattr(self, f"{name}_deadline_s"),
            retries=self.retries,
        )
