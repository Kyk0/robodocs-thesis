"""Settings of the web server: address, limits, sign-in and log files."""

from __future__ import annotations

import base64
import binascii
from typing import Literal

from pydantic import (
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

from robodocs.config.base import (
    PROJECT_ROOT,
    CommaList,
    SettingsError,
    SettingsGroup,
    UserPath,
    _is_loopback,
)


class ServerSettings(SettingsGroup):
    host: str = "127.0.0.1"
    port: int = Field(8090, ge=1, le=65535)
    cors_origins: CommaList = ()
    access_code: SecretStr = SecretStr("")

    @field_validator("access_code")
    @classmethod
    def _long_enough(cls, value: SecretStr) -> SecretStr:
        if value.get_secret_value() and len(value.get_secret_value()) < 12:
            raise ValueError("must be at least 12 characters")
        return value

    def check_exposure(self) -> None:
        if not _is_loopback(self.host) and not self.access_code.get_secret_value():
            raise SettingsError(
                "RAG_HOST is not loopback: set RAG_ACCESS_CODE too, "
                "the API must not be open to the network"
            )


class LimitSettings(SettingsGroup):
    max_body_bytes: int = Field(100_000, ge=1)
    max_header_count: int = Field(50, ge=1)
    max_header_bytes: int = Field(8192, ge=1)
    max_question_chars: int = Field(4000, ge=1)
    max_log_chars: int = Field(12_000, ge=1)
    rate_limit_per_min: int = Field(10, ge=0)
    ask_rate_burst: int = Field(5, ge=0)
    ask_rate_per_min: int = Field(10, ge=0)
    max_concurrent: int = Field(4, ge=1)
    max_queue: int = Field(16, ge=0)
    queue_wait_s: float = Field(60, gt=0)


class AuthSettings(SettingsGroup):
    auth_mode: Literal["code", "accounts"] = Field("code")
    secret_key: SecretStr = Field(SecretStr(""), validation_alias="APP_SECRET_KEY")
    cookie_secure: bool = Field(True)
    max_failed_logins: int = Field(5, ge=1)
    lockout_seconds: int = Field(900, ge=0)
    login_attempts_per_min: int = Field(10, ge=1)
    session_idle_seconds: int = Field(1800, ge=60)
    session_absolute_seconds: int = Field(43_200, ge=60)
    pending_seconds: int = Field(300, ge=30)
    min_password_length: int = Field(12, ge=8)
    signup: bool = True

    @field_validator("secret_key")
    @classmethod
    def _thirty_two_bytes(cls, value: SecretStr) -> SecretStr:
        text = value.get_secret_value()
        if not text:
            return value
        try:
            ok = len(base64.urlsafe_b64decode(text.encode())) == 32
        except (binascii.Error, ValueError):
            ok = False
        if not ok:
            raise ValueError("must be 32 random bytes, base64url-encoded")
        return value

    @model_validator(mode="after")
    def _idle_within_absolute(self) -> AuthSettings:
        if self.session_idle_seconds > self.session_absolute_seconds:
            raise ValueError(
                "RAG_SESSION_IDLE_SECONDS must not exceed RAG_SESSION_ABSOLUTE_SECONDS"
            )
        return self

    @model_validator(mode="after")
    def _accounts_need_a_key(self) -> AuthSettings:
        if self.auth_mode == "accounts" and not self.secret_key.get_secret_value():
            raise ValueError("RAG_AUTH_MODE=accounts needs APP_SECRET_KEY (TOTP secrets)")
        return self


class LoggingSettings(SettingsGroup):
    query_log_on: bool = True
    query_log: UserPath = Field(PROJECT_ROOT / "logs" / "queries.jsonl")
    request_log: UserPath = PROJECT_ROOT / "logs" / "app.log"
