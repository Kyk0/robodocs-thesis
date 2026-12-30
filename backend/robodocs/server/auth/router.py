"""Endpoints of sign-in and the user's own account (/api/auth)."""

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from robodocs.server.auth import schemas
from robodocs.server.auth.service import Caller
from robodocs.server.common import schemas as common
from robodocs.server.common.deps import (
    ACCOUNT_WRITES,
    SESSION_COOKIE,
    TEMPORARY_PASSWORD_OK,
    AccountDep,
    CallerDep,
    StateDep,
    csrf_header,
    login_client,
)
from robodocs.server.common.errors import ApiError, from_account_error
from robodocs.server.common.exceptions import AccountError
from robodocs.server.common.state import AppState
from robodocs.server.users.service import UserService

router = APIRouter(prefix="/api/auth", tags=["auth"])

NO_STORE = {
    "headers": {
        "Cache-Control": {
            "description": "Always `no-store`: the body holds a secret.",
            "schema": {"type": "string", "const": "no-store"},
        }
    }
}

CONFIRM_FLAG = {"x-confirm-password": True}


def _accounts(state: AppState):
    if not state.accounts_mode:
        raise ApiError(404, "accounts are off on this server (RAG_AUTH_MODE=code)")
    return state.accounts


def _set_cookie(response: Response, state: AppState, token: str, max_age: int) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=max_age,
        path="/",
        httponly=True,
        samesite="strict",
        secure=state.accounts.cookie_secure,
    )


def me_of(user) -> dict:
    totp = user.totp_enabled if isinstance(user, Caller) else user.has_two_factor
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "totp_enabled": totp,
        "password_change_required": user.must_change_password,
    }


@router.post("/login", response_model=schemas.LoginResponse, dependencies=[Depends(csrf_header)])
def login(body: schemas.LoginRequest, request: Request, response: Response, state: StateDep):
    store = _accounts(state)
    state.logins.check(login_client(request))
    with store.scope() as db:
        signed = store.auth(db).login(
            body.username, body.password, request.headers.get("user-agent")
        )
    if signed.pending_token:
        return {"two_factor_required": True, "pending_token": signed.pending_token}
    _set_cookie(response, state, signed.token, state.settings.auth.session_absolute_seconds)
    return {"ok": True, "password_change_required": signed.password_change_required}


@router.post(
    "/signup", response_model=common.Ok, status_code=201, dependencies=[Depends(csrf_header)]
)
def signup(body: schemas.SignupRequest, request: Request, state: StateDep):
    store = _accounts(state)
    if not state.settings.auth.signup:
        raise ApiError(404, "sign-up is off on this server; ask an admin for an account")
    state.signups.check(login_client(request))
    try:
        with store.scope() as db:
            UserService(db, store.hasher).request_account(body.username, body.password, body.note)
    except AccountError as error:
        raise from_account_error(error) from None
    return {"ok": True}


@router.post("/2fa", response_model=common.Ok, dependencies=[Depends(csrf_header)])
def login_second_factor(
    body: schemas.SecondFactorRequest, request: Request, response: Response, state: StateDep
):
    store = _accounts(state)
    state.logins.check(login_client(request))
    with store.scope() as db:
        signed = store.auth(db).second_factor(
            body.pending_token, body.code, body.recovery_code, request.headers.get("user-agent")
        )
    _set_cookie(response, state, signed.token, state.settings.auth.session_absolute_seconds)
    return {"ok": True}


@router.get("/me", response_model=schemas.Me, dependencies=TEMPORARY_PASSWORD_OK)
def get_me(caller: CallerDep):
    return me_of(caller)


@router.post(
    "/logout",
    response_model=common.Ok,
    dependencies=[*TEMPORARY_PASSWORD_OK, Depends(csrf_header)],
)
def logout(caller: CallerDep, response: Response, state: StateDep):
    with state.accounts.scope() as db:
        state.accounts.auth(db).logout(caller)
    _set_cookie(response, state, "", 0)
    return {"ok": True}


@router.post(
    "/password",
    response_model=common.Ok,
    dependencies=[*TEMPORARY_PASSWORD_OK, Depends(csrf_header)],
)
def change_password(body: schemas.PasswordChangeRequest, caller: CallerDep, state: StateDep):
    with state.accounts.scope() as db:
        state.accounts.auth(db).change_password(caller, body.current, body.new)
    return {"ok": True}


def _no_store(payload: dict) -> JSONResponse:
    return JSONResponse(payload, headers={"Cache-Control": "no-store"})


@router.post(
    "/2fa/enroll",
    response_model=schemas.TwoFactorEnrollResponse,
    dependencies=ACCOUNT_WRITES,
    responses={200: NO_STORE},
)
def enroll_two_factor(caller: AccountDep, state: StateDep):
    with state.accounts.scope() as db:
        secret, uri = state.accounts.auth(db).enroll_two_factor(caller)
    return _no_store({"secret": secret, "otpauth_uri": uri})


@router.post(
    "/2fa/confirm",
    response_model=schemas.RecoveryCodesResponse,
    dependencies=ACCOUNT_WRITES,
    responses={200: NO_STORE},
)
def confirm_two_factor(body: schemas.TwoFactorCodeRequest, caller: AccountDep, state: StateDep):
    with state.accounts.scope() as db:
        codes = state.accounts.auth(db).confirm_two_factor(caller, body.code)
    return _no_store({"recovery_codes": codes})


@router.post(
    "/2fa/recovery-codes",
    response_model=schemas.RecoveryCodesResponse,
    dependencies=ACCOUNT_WRITES,
    responses={200: NO_STORE},
    openapi_extra=CONFIRM_FLAG,
)
def renew_recovery_codes(body: schemas.Confirmed, caller: AccountDep, state: StateDep):
    with state.accounts.scope() as db:
        codes = state.accounts.auth(db).renew_recovery_codes(caller, body.password)
    return _no_store({"recovery_codes": codes})


@router.post(
    "/2fa/disable",
    response_model=schemas.Me,
    dependencies=ACCOUNT_WRITES,
    openapi_extra=CONFIRM_FLAG,
)
def disable_two_factor(body: schemas.Confirmed, caller: AccountDep, state: StateDep):
    with state.accounts.scope() as db:
        user = state.accounts.auth(db).disable_two_factor(caller, body.password)
        return me_of(user)
