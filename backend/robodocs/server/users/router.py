"""Endpoints of the admin pages: users, roles, resets, sessions, audit log."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import JSONResponse

from robodocs.server.auth import schemas as auth
from robodocs.server.auth.router import CONFIRM_FLAG, NO_STORE
from robodocs.server.common import schemas as common
from robodocs.server.common.deps import ADMIN, AdminDep, StateDep, csrf_header
from robodocs.server.common.errors import admin_error
from robodocs.server.common.exceptions import AccountError
from robodocs.server.users import schemas
from robodocs.server.users.admin import AdminService, UserRow
from robodocs.storage.sql.models import User
from robodocs.storage.sql.repositories.audit import AuditFilter
from robodocs.storage.sql.repositories.users import UserFilter

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=ADMIN)
WRITE = {"dependencies": [Depends(csrf_header)], "openapi_extra": CONFIRM_FLAG}
Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=200)]
UserId = Annotated[int, Path(ge=1)]


def _time(seconds: float | None) -> datetime | None:
    return None if seconds is None else datetime.fromtimestamp(seconds, UTC)


def _seconds(at: datetime | None) -> float | None:
    return None if at is None else at.timestamp()


def user_view(row: UserRow) -> dict:
    user = row.user
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "status": "pending" if user.pending else "disabled" if user.disabled else "active",
        "totp_enabled": user.has_two_factor,
        "password_change_required": user.must_change_password,
        "password_expires": _time(user.password_expires_at),
        "created": _time(user.created_at),
        "last_login": _time(row.last_login),
        "active_sessions": row.active_sessions,
        "signup_note": user.signup_note,
    }


@contextmanager
def _service(state, caller) -> Iterator[tuple[AdminService, User]]:
    try:
        with state.accounts.scope() as db:
            policy = state.accounts.policy
            service = AdminService(
                db,
                state.accounts.hasher,
                max_failures=policy.max_failures,
                lockout_seconds=policy.lockout_seconds,
            )
            yield service, db.get(User, caller.id)
    except AccountError as error:
        raise admin_error(error) from None


def _no_store(payload: dict, status: int = 200) -> JSONResponse:
    body = schemas.TemporaryPassword.model_validate(payload).model_dump(mode="json")
    return JSONResponse(body, status, headers={"Cache-Control": "no-store"})


@router.get("/users", response_model=schemas.UserPage)
def list_users(
    caller: AdminDep,
    state: StateDep,
    q: Annotated[str, Query()] = "",
    role: auth.Role | None = None,
    status: schemas.UserStatus | None = None,
    offset: Offset = 0,
    limit: Limit = 50,
):
    disabled = None if status in (None, schemas.UserStatus.pending) else status == "disabled"
    pending = None if status is None else status == schemas.UserStatus.pending
    filters = UserFilter(q, role.value if role else None, disabled, pending)
    with _service(state, caller) as (service, actor):
        rows, total = service.user_page(actor, filters, offset, limit)
        waiting = service.users.pending_count()
        return {"users": [user_view(r) for r in rows], "total": total, "pending": waiting}


@router.get("/users/{user_id}", response_model=schemas.AdminUser)
def get_user(user_id: UserId, caller: AdminDep, state: StateDep):
    with _service(state, caller) as (service, actor):
        return user_view(service.user_detail(actor, user_id))


@router.post(
    "/users",
    response_model=schemas.TemporaryPassword,
    status_code=201,
    responses={201: NO_STORE},
    **WRITE,
)
def create_user(body: schemas.UserCreateRequest, caller: AdminDep, state: StateDep):
    with _service(state, caller) as (service, actor):
        user, one_time = service.create_user(actor, body.username, body.password)
        payload = {
            "user": user_view(service.row(user)),
            "temporary_password": one_time,
            "expires": _time(user.password_expires_at),
        }
    return _no_store(payload, 201)


@router.patch("/users/{user_id}", response_model=schemas.AdminUser, **WRITE)
def update_user(
    user_id: UserId, body: schemas.UserUpdateRequest, caller: AdminDep, state: StateDep
):
    disabled = None if body.status is None else body.status == schemas.UserStatus.disabled
    role = body.role.value if body.role else None
    with _service(state, caller) as (service, actor):
        user = service.update_user(actor, user_id, body.password, role=role, disabled=disabled)
        return user_view(service.row(user))


@router.post("/users/{user_id}/approve", response_model=schemas.AdminUser, **WRITE)
def approve_user(user_id: UserId, body: auth.Confirmed, caller: AdminDep, state: StateDep):
    with _service(state, caller) as (service, actor):
        return user_view(service.row(service.approve(actor, user_id, body.password)))


@router.post("/users/{user_id}/reject", response_model=common.Ok, **WRITE)
def reject_user(user_id: UserId, body: auth.Confirmed, caller: AdminDep, state: StateDep):
    with _service(state, caller) as (service, actor):
        service.reject(actor, user_id, body.password)
    return {"ok": True}


@router.post("/users/{user_id}/delete", response_model=common.Ok, **WRITE)
def delete_user(user_id: UserId, body: auth.Confirmed, caller: AdminDep, state: StateDep):
    with _service(state, caller) as (service, actor):
        service.delete_user(actor, user_id, body.password)
    return {"ok": True}


@router.post(
    "/users/{user_id}/password-reset",
    response_model=schemas.TemporaryPassword,
    responses={200: NO_STORE},
    **WRITE,
)
def reset_password(user_id: UserId, body: auth.Confirmed, caller: AdminDep, state: StateDep):
    with _service(state, caller) as (service, actor):
        one_time = service.reset_password(actor, user_id, body.password)
        user = service.users.get(user_id)
        payload = {
            "user": user_view(service.row(user)),
            "temporary_password": one_time,
            "expires": _time(user.password_expires_at),
        }
    return _no_store(payload)


@router.post("/users/{user_id}/2fa-reset", response_model=schemas.AdminUser, **WRITE)
def reset_two_factor(user_id: UserId, body: auth.Confirmed, caller: AdminDep, state: StateDep):
    with _service(state, caller) as (service, actor):
        user = service.reset_two_factor(actor, user_id, body.password)
        return user_view(service.row(user))


@router.post("/users/{user_id}/sessions/revoke", response_model=common.Ok, **WRITE)
def revoke_sessions(user_id: UserId, body: auth.Confirmed, caller: AdminDep, state: StateDep):
    with _service(state, caller) as (service, actor):
        service.end_sessions(actor, user_id, body.password)
    return {"ok": True}


@router.get("/audit", response_model=schemas.AuditPage)
def list_audit(
    caller: AdminDep,
    state: StateDep,
    actor_id: int | None = None,
    target_id: int | None = None,
    event: Annotated[str | None, Query()] = None,
    since: datetime | None = None,
    until: datetime | None = None,
    offset: Offset = 0,
    limit: Limit = 50,
):
    filters = AuditFilter(actor_id, target_id, event, _seconds(since), _seconds(until))
    with _service(state, caller) as (service, actor):
        rows, total = service.audit_page(actor, filters, offset, limit)
        return {"entries": [_entry(row) for row in rows], "total": total}


def _entry(row) -> dict:
    details = json.loads(row.details) if row.details else {}
    return {
        "id": row.id,
        "at": _time(row.ts),
        "event": row.event,
        "actor_id": row.actor_id,
        "actor": row.actor_name,
        "target_id": row.user_id,
        "target": row.target_name,
        "ip": None,
        "details": {
            "before": _text(details.get("old")),
            "after": _text(details.get("new")),
            "action": _text(details.get("action")),
            "reason": _text(details.get("reason")),
        },
    }


def _text(value) -> str | None:
    return None if value is None else str(value)
