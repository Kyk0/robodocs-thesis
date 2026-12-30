"""Requests and replies of the admin pages."""

from datetime import datetime
from enum import StrEnum

from pydantic import Field, model_validator

from robodocs.server.auth.schemas import Confirmed, Role
from robodocs.server.common.schemas import Reply

USERNAME = r"^[A-Za-z0-9_.-]+$"


class UserStatus(StrEnum):
    active = "active"
    disabled = "disabled"
    pending = "pending"


class AdminUser(Reply):
    id: int
    username: str
    role: Role
    status: UserStatus
    totp_enabled: bool
    password_change_required: bool
    password_expires: datetime | None
    created: datetime
    last_login: datetime | None
    active_sessions: int
    signup_note: str | None


class UserPage(Reply):
    users: list[AdminUser]
    total: int
    pending: int


class UserCreateRequest(Confirmed):
    username: str = Field(min_length=3, max_length=64, pattern=USERNAME)


class TemporaryPassword(Reply):
    user: AdminUser
    temporary_password: str
    expires: datetime


class UserUpdateRequest(Confirmed):
    role: Role | None = None
    status: UserStatus | None = None

    @model_validator(mode="after")
    def one_change(self) -> "UserUpdateRequest":
        if self.role is None and self.status is None:
            raise ValueError("send role, status or both")
        return self


class AuditDetails(Reply):
    before: str | None = None
    after: str | None = None
    action: str | None = None
    reason: str | None = None


class AuditEntry(Reply):
    id: int
    at: datetime
    event: str
    actor_id: int | None
    actor: str | None
    target_id: int | None
    target: str | None
    ip: str | None
    details: AuditDetails = AuditDetails()


class AuditPage(Reply):
    entries: list[AuditEntry]
    total: int
