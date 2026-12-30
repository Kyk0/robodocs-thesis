"""Shared pieces of the API contract: base classes, the error document and small replies."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Reply(BaseModel):
    model_config = ConfigDict(extra="ignore")


class OpenReply(BaseModel):
    model_config = ConfigDict(extra="allow")


class ErrorCode(StrEnum):
    reauth_failed = "reauth_failed"
    two_factor_required = "two_factor_required"
    password_change_required = "password_change_required"
    last_admin = "last_admin"
    self_action = "self_action"
    target_is_admin = "target_is_admin"
    llm_unavailable = "llm_unavailable"
    rate_limited = "rate_limited"


class ErrorResponse(Reply):
    error: str
    code: ErrorCode | None = None
    kind: str | None = None


class Ok(Reply):
    ok: bool = True
