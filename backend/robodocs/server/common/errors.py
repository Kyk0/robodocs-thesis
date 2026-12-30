"""HTTP error replies: every 4xx and 5xx body is an ErrorResponse."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from robodocs.rag.checks import guard
from robodocs.server.auth.service import LoginFailed
from robodocs.server.auth.totp import SecretKeyError
from robodocs.server.common import exceptions as account_errors
from robodocs.server.common import schemas as common

CSRF_HEADER = "x-requested-with"


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        message: str,
        code: common.ErrorCode | None = None,
        kind: str | None = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.status, self.headers = status, headers
        self.body = common.ErrorResponse(error=message, code=code, kind=kind)


def error_reply(status: int, body: common.ErrorResponse, headers=None) -> JSONResponse:
    return JSONResponse(body.model_dump(mode="json", exclude_none=True), status, headers)


_ACCOUNT_ERRORS: list[tuple[type[account_errors.AccountError], int, common.ErrorCode | None]] = [
    (LoginFailed, 401, None),
    (account_errors.ReauthFailed, 403, common.ErrorCode.reauth_failed),
    (account_errors.TwoFactorRequired, 403, common.ErrorCode.two_factor_required),
    (account_errors.PasswordChangeRequired, 403, common.ErrorCode.password_change_required),
    (account_errors.LastAdmin, 409, common.ErrorCode.last_admin),
    (account_errors.SelfAction, 409, common.ErrorCode.self_action),
    (account_errors.TargetIsAdmin, 409, common.ErrorCode.target_is_admin),
    (account_errors.AccountLocked, 403, None),
    (account_errors.NotAllowed, 403, None),
    (account_errors.NotFound, 404, None),
    (account_errors.Conflict, 409, None),
    (account_errors.InvalidInput, 400, None),
    (account_errors.AccountError, 400, None),
]


def from_account_error(error: account_errors.AccountError) -> ApiError:
    for kind, status, code in _ACCOUNT_ERRORS:
        if isinstance(error, kind):
            return ApiError(status, str(error), code)
    raise AssertionError("unreachable")


def admin_error(error: account_errors.AccountError) -> ApiError:
    if isinstance(error, account_errors.TwoFactorRequired | account_errors.PasswordChangeRequired):
        return ApiError(409, str(error), common.ErrorCode.two_factor_required)
    return from_account_error(error)


def _log_unavailable(request: Request, status: int, message: str) -> None:
    if status == 503:
        request.state.log_fields.setdefault("error", message)


async def on_api_error(request: Request, error: ApiError) -> JSONResponse:
    _log_unavailable(request, error.status, str(error))
    return error_reply(error.status, error.body, error.headers)


async def on_account_error(request: Request, error: account_errors.AccountError) -> JSONResponse:
    return await on_api_error(request, from_account_error(error))


async def on_rejected(request: Request, error: guard.Rejected) -> JSONResponse:
    _log_unavailable(request, error.status, str(error))
    headers = dict(getattr(error, "headers", ()) or ())
    code = common.ErrorCode.rate_limited if error.status == 429 else None
    return error_reply(error.status, common.ErrorResponse(error=str(error), code=code), headers)


async def on_secret_key_error(request: Request, error: SecretKeyError) -> JSONResponse:
    return error_reply(
        503,
        common.ErrorResponse(
            error="two-factor login is not available: the server has no usable secret key"
        ),
    )


async def on_http_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
    return error_reply(
        error.status_code, common.ErrorResponse(error=str(error.detail)), error.headers
    )


async def on_invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    problems = list(error.errors())
    csrf = [p for p in problems if tuple(p["loc"]) == ("header", CSRF_HEADER)]
    others = [p for p in problems if p not in csrf]
    if csrf and not others:
        return error_reply(403, common.ErrorResponse(error="missing X-Requested-With header"))
    first = others[0]
    where = ".".join(str(part) for part in first["loc"][1:]) or "body"
    return error_reply(400, common.ErrorResponse(error=f"'{where}': {first['msg']}"))


HANDLERS = {
    ApiError: on_api_error,
    account_errors.AccountError: on_account_error,
    guard.Rejected: on_rejected,
    SecretKeyError: on_secret_key_error,
    StarletteHTTPException: on_http_error,
    RequestValidationError: on_invalid_request,
}
