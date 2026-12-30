"""Access rules and other per-request dependencies."""

import hmac
import time
from http.cookies import CookieError, SimpleCookie
from typing import Annotated

from fastapi import Depends, Header, Request, Security
from fastapi.security import APIKeyCookie, HTTPBearer

from robodocs.server.auth.service import Caller
from robodocs.server.common import throttle
from robodocs.server.common.errors import ApiError
from robodocs.server.common.schemas import ErrorCode
from robodocs.server.common.state import AppState
from robodocs.server.users.events import AuditAction
from robodocs.storage.sql.repositories.audit import AuditRepository

SESSION_COOKIE = "rag_session"

access_code = HTTPBearer(
    scheme_name="accessCode",
    auto_error=False,
)
session = APIKeyCookie(
    name=SESSION_COOKIE,
    scheme_name="session",
    auto_error=False,
)


def app_state(request: Request) -> AppState:
    return request.app.state.app


def client_key(request: Request) -> str | None:
    peer = request.client.host if request.client else None
    return throttle.client_key(peer, request.headers.get("x-forwarded-for"))


def limit_key(request: Request) -> str:
    state = app_state(request)
    caller = _caller(request, state) if state.accounts_mode else None
    peer = request.client.host if request.client else None
    user_id = caller.id if caller else None
    return throttle.limit_key(user_id, peer, request.headers.get("x-forwarded-for"))


def login_client(request: Request) -> str:
    return client_key(request) or (request.client.host if request.client else "local")


def session_token(request: Request) -> str | None:
    jar = SimpleCookie()
    try:
        jar.load(request.headers.get("cookie") or "")
    except CookieError:
        return None
    morsel = jar.get(SESSION_COOKIE)
    return morsel.value if morsel else None


def csrf_header(
    x_requested_with: Annotated[str, Header()],
) -> None:
    pass


def _check_access_code(request: Request, state: AppState) -> None:
    code = state.settings.server.access_code.get_secret_value()
    forwarded = request.headers.get("x-forwarded-for")
    if not code:
        if forwarded:
            raise ApiError(
                403,
                "this server has no access code configured; set RAG_ACCESS_CODE "
                "before putting it behind a reverse proxy",
            )
        return
    sent = (request.headers.get("authorization") or "").removeprefix("Bearer ").strip()
    if hmac.compare_digest(sent.encode(), code.encode()):
        return
    state.access_fails.check(client_key(request))
    raise ApiError(401, "access code missing or wrong")


def _caller(request: Request, state: AppState) -> Caller | None:
    if not hasattr(request.state, "caller"):
        caller = None
        token = session_token(request)
        if token:
            with state.accounts.scope() as db:
                caller = state.accounts.auth(db).caller(token)
        request.state.caller = caller
    return request.state.caller


def _own_password_set(caller: Caller) -> None:
    if caller.must_change_password:
        raise ApiError(
            403,
            "change your temporary password first",
            ErrorCode.password_change_required,
        )


def require_signed_in(request: Request) -> Caller | None:
    state = app_state(request)
    if not state.accounts_mode:
        _check_access_code(request, state)
        return None
    caller = _caller(request, state)
    if caller is None:
        raise ApiError(401, "not logged in")
    _own_password_set(caller)
    return caller


def require_session(request: Request) -> Caller:
    state = app_state(request)
    if not state.accounts_mode:
        raise ApiError(404, "accounts are off on this server (RAG_AUTH_MODE=code)")
    caller = _caller(request, state)
    if caller is None:
        raise ApiError(401, "not logged in")
    return caller


def require_account(request: Request) -> Caller:
    caller = require_session(request)
    _own_password_set(caller)
    return caller


def _refuse_admin(request: Request, state: AppState, caller: Caller, error: ApiError) -> None:
    minute = int(time.time() // 60)
    key = (caller.token_hash, request.url.path)
    if state.admin_refusals.get(key) != minute:
        state.admin_refusals[key] = minute
        if len(state.admin_refusals) > 10_000:
            state.admin_refusals.clear()
        with state.accounts.scope() as db:
            AuditRepository(db).record(
                AuditAction.DENIED,
                ts=time.time(),
                user_id=caller.id,
                actor_id=caller.id,
                actor_name=caller.username,
                target_name=caller.username,
                details={
                    "action": f"{request.method} {request.url.path}",
                    "reason": error.body.code or "forbidden",
                },
            )
    raise error


def require_admin(request: Request) -> Caller:
    state = app_state(request)
    caller = require_account(request)
    state.admin_requests.check(f"user:{caller.id}")
    if not caller.is_admin:
        _refuse_admin(request, state, caller, ApiError(403, "admins only"))
    if not caller.totp_enabled:
        error = ApiError(
            403, "switch on 2FA before using admin pages", ErrorCode.two_factor_required
        )
        _refuse_admin(request, state, caller, error)
    return caller


def require_ops_access(request: Request) -> None:
    state = app_state(request)
    if state.accounts_mode:
        caller = _caller(request, state)
        if caller is None or not caller.is_admin:
            raise ApiError(403, "admins only")
        if not caller.totp_enabled:
            raise ApiError(
                403, "switch on 2FA before using admin pages", ErrorCode.two_factor_required
            )


def limit_requests(request: Request) -> None:
    app_state(request).requests.check(limit_key(request))


def limit_questions(request: Request) -> None:
    state = app_state(request)
    key = limit_key(request)
    state.requests.check(key)
    state.questions.check(key)


_SCHEMES = [Security(access_code), Security(session)]
SIGNED_IN = [*_SCHEMES, Depends(require_signed_in)]
WRITES = [*SIGNED_IN, Depends(csrf_header)]
ACCOUNT = [Security(session), Depends(require_account)]
ACCOUNT_WRITES = [*ACCOUNT, Depends(csrf_header)]
TEMPORARY_PASSWORD_OK = [Security(session), Depends(require_session)]
ADMIN = [*ACCOUNT, Depends(require_admin)]
OPS = [*SIGNED_IN, Depends(require_ops_access)]

CallerDep = Annotated[Caller, Depends(require_session)]
AccountDep = Annotated[Caller, Depends(require_account)]
AdminDep = Annotated[Caller, Depends(require_admin)]
SignedInDep = Annotated[Caller | None, Depends(require_signed_in)]
StateDep = Annotated[AppState, Depends(app_state)]
