"""Requests and replies of sign-in, two-factor login and the user's own account."""

from enum import StrEnum

from pydantic import Field, model_validator

from robodocs.server.common.schemas import Reply, Schema

TOTP_CODE = r"^\d{6}$"


class Confirmed(Schema):
    password: str = Field(min_length=1)


class Role(StrEnum):
    user = "user"
    admin = "admin"


class LoginRequest(Schema):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class SignupRequest(Schema):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=1)
    note: str | None = Field(None, max_length=300)


class LoginResponse(Reply):
    ok: bool = False
    two_factor_required: bool = False
    pending_token: str | None = None
    password_change_required: bool = False


class SecondFactorRequest(Schema):
    pending_token: str = Field(min_length=1)
    code: str | None = Field(None, pattern=TOTP_CODE)
    recovery_code: str | None = Field(None, min_length=1)

    @model_validator(mode="after")
    def one_factor(self) -> "SecondFactorRequest":
        if (self.code is None) == (self.recovery_code is None):
            raise ValueError("send exactly one of code or recovery_code")
        return self


class Me(Reply):
    id: int
    username: str
    role: Role
    totp_enabled: bool
    password_change_required: bool = False


class PasswordChangeRequest(Schema):
    current: str = Field(min_length=1)
    new: str = Field(min_length=1)


class TwoFactorEnrollResponse(Reply):
    secret: str
    otpauth_uri: str


class TwoFactorCodeRequest(Schema):
    code: str = Field(pattern=TOTP_CODE)


class RecoveryCodesResponse(Reply):
    recovery_codes: list[str]
