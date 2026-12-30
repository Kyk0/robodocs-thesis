"""Admin actions on users: list, create, change, reset, delete, audit log."""

import secrets
from collections.abc import Sequence
from dataclasses import dataclass

from robodocs.server.common.exceptions import (
    AccountError,
    AccountLocked,
    InvalidInput,
    LastAdmin,
    NotAllowed,
    NotFound,
    PasswordChangeRequired,
    ReauthFailed,
    SelfAction,
    TargetIsAdmin,
    TwoFactorRequired,
)
from robodocs.server.users.events import AuditAction
from robodocs.server.users.service import _Base
from robodocs.storage.sql.models import ADMIN, USER, AuditEvent, User
from robodocs.storage.sql.repositories.audit import AuditFilter
from robodocs.storage.sql.repositories.users import UserFilter


@dataclass(frozen=True)
class UserRow:
    user: User
    active_sessions: int
    last_login: float | None


class AdminService(_Base):
    def _refuse(
        self,
        error: AccountError,
        event: str,
        actor: User,
        target: User | None,
        target_id: int | None = None,
        **details,
    ):
        kind = AuditAction.REAUTH_FAILED if isinstance(error, ReauthFailed) else AuditAction.DENIED
        self._audit(kind, actor, target, target_id, action=event, reason=error.code, **details)
        raise error

    def _check_admin(self, actor: User, event: str, target_id: int | None) -> None:
        if not actor.is_admin or actor.disabled:
            self._refuse(NotAllowed("admins only"), event, actor, None, target_id)
        if actor.locked_until > self.clock():
            self._refuse(AccountLocked("too many wrong passwords"), event, actor, None, target_id)
        if not actor.has_two_factor:
            self._refuse(
                TwoFactorRequired("switch on 2FA before using admin pages"),
                event,
                actor,
                None,
                target_id,
            )
        if actor.must_change_password:
            self._refuse(
                PasswordChangeRequired("set your own password first"),
                event,
                actor,
                None,
                target_id,
            )

    def _fresh(self, actor: User) -> User:
        self.session.flush()
        user = self.session.get(User, actor.id, populate_existing=True)
        if user is None:
            raise NotAllowed("admins only")
        return user

    def _dangerous(
        self, actor: User, password: str, event: str, target_id: int | None
    ) -> tuple[User, dict[int, User]]:
        locked = self.users.lock_admins_and(actor.id)
        actor = locked.get(actor.id)
        if actor is None:
            raise NotAllowed("admins only")
        self._check_admin(actor, event, target_id)
        if not self._check_password(actor, password):
            self._refuse(ReauthFailed("password is wrong"), event, actor, None, target_id)
        return actor, locked

    def _target(self, actor: User, target_id: int, event: str) -> User:
        user = self.users.get(target_id)
        if user is None:
            self._refuse(NotFound("no such user"), event, actor, None, target_id)
        return user

    def _target_not_self(self, actor: User, target: User, event: str) -> None:
        if target.id == actor.id:
            self._refuse(SelfAction("another admin must do this"), event, actor, target)

    def _target_not_admin(self, actor: User, target: User, event: str) -> None:
        if target.is_admin:
            self._refuse(
                TargetIsAdmin("an admin's password and 2FA are reset on the command line"),
                event,
                actor,
                target,
            )

    def _guard_last_admin(self, actor: User, target: User, locked: dict[int, User], event: str):
        usable = [u.id for u in locked.values() if u.is_usable_admin]
        if usable == [target.id]:
            self._refuse(LastAdmin("the last admin must stay"), event, actor, target)

    def _log(self, event: str, actor: User, target: User, **details) -> None:
        self._audit(event, actor, target, **details)

    def audit_page(
        self, actor: User, filters: AuditFilter, offset: int = 0, limit: int = 50
    ) -> tuple[Sequence[AuditEvent], int]:
        self._check_admin(self._fresh(actor), "view_audit_log", filters.target_id)
        return self.audit.page(filters, offset, limit)

    def user_page(
        self, actor: User, filters: UserFilter, offset: int = 0, limit: int = 50
    ) -> tuple[list[UserRow], int]:
        self._check_admin(self._fresh(actor), "list_users", None)
        users, total = self.users.page(filters, offset, limit)
        return self._rows(users), total

    def user_detail(self, actor: User, target_id: int) -> UserRow:
        actor = self._fresh(actor)
        self._check_admin(actor, "view_user", target_id)
        target = self.users.get(target_id)
        if target is None:
            raise NotFound("no such user")
        return self._rows([target])[0]

    def row(self, user: User) -> UserRow:
        return self._rows([user])[0]

    def _rows(self, users: Sequence[User]) -> list[UserRow]:
        ids = [u.id for u in users]
        sessions = self.users.active_sessions(ids, self.clock())
        logins = self.audit.last_event(ids, AuditAction.LOGIN_OK)
        return [UserRow(u, sessions.get(u.id, 0), logins.get(u.id)) for u in users]

    def create_user(self, actor: User, username: str, password: str) -> tuple[User, str]:
        event = AuditAction.USER_CREATED
        actor, _ = self._dangerous(actor, password, event, None)
        try:
            user = self._new_user(username, secrets.token_urlsafe(32), USER)
        except AccountError as error:
            self._refuse(error, event, actor, None, username=(username or "").strip())
        one_time = self.one_time_password(user)
        self._log(event, actor, user)
        return user, one_time

    def reset_password(self, actor: User, target_id: int, password: str) -> str:
        event = AuditAction.PASSWORD_RESET
        actor, _ = self._dangerous(actor, password, event, target_id)
        target = self._target(actor, target_id, event)
        self._target_not_self(actor, target, event)
        self._target_not_admin(actor, target, event)
        one_time = self.one_time_password(target)
        self._log(event, actor, target, sessions_ended=self.users.end_sessions(target))
        return one_time

    def end_sessions(self, actor: User, target_id: int, password: str) -> int:
        event = AuditAction.SESSIONS_REVOKED
        actor, _ = self._dangerous(actor, password, event, target_id)
        target = self._target(actor, target_id, event)
        self._target_not_self(actor, target, event)
        ended = self.users.end_sessions(target)
        self._log(event, actor, target, sessions_ended=ended)
        return ended

    def update_user(
        self,
        actor: User,
        target_id: int,
        password: str,
        role: str | None = None,
        disabled: bool | None = None,
    ) -> User:
        if role is None and disabled is None:
            raise InvalidInput("send role, status or both")
        if role is not None:
            event = AuditAction.ROLE_CHANGED
        else:
            event = AuditAction.USER_DISABLED if disabled else AuditAction.USER_ENABLED
        actor, locked = self._dangerous(actor, password, event, target_id)
        target = self._target(actor, target_id, event)
        self._target_not_self(actor, target, event)
        role_changes = role is not None and role != target.role
        status_changes = disabled is not None
        if role_changes:
            if not self.users.role_exists(role):
                self._refuse(InvalidInput(f"unknown role {role!r}"), event, actor, target)
            if role == ADMIN and not target.has_two_factor:
                self._refuse(
                    TwoFactorRequired("the user must switch on 2FA before becoming admin"),
                    event,
                    actor,
                    target,
                )
            if role == ADMIN and target.must_change_password:
                self._refuse(
                    PasswordChangeRequired("the user must set their own password first"),
                    event,
                    actor,
                    target,
                )
        loses_admin = target.is_admin and (
            (role_changes and role != ADMIN) or (status_changes and disabled)
        )
        if loses_admin:
            self._guard_last_admin(actor, target, locked, event)
        ended = 0
        if role_changes or (status_changes and disabled):
            ended = self.users.end_sessions(target)
        if role_changes:
            old = target.role
            target.role = role
            self._log(AuditAction.ROLE_CHANGED, actor, target, old=old, new=role)
        if status_changes:
            target.disabled = disabled
            if disabled:
                self._log(AuditAction.USER_DISABLED, actor, target, sessions_ended=ended)
            else:
                self._log(AuditAction.USER_ENABLED, actor, target)
        return target

    def reset_two_factor(self, actor: User, target_id: int, password: str) -> User:
        event = AuditAction.TWO_FACTOR_RESET
        actor, _ = self._dangerous(actor, password, event, target_id)
        target = self._target(actor, target_id, event)
        self._target_not_self(actor, target, event)
        self._target_not_admin(actor, target, event)
        self.users.remove_two_factor(target)
        self.users.end_sessions(target)
        self._log(event, actor, target)
        return target

    def _pending_target(self, actor: User, target_id: int, password: str, event: str) -> User:
        actor, _ = self._dangerous(actor, password, event, target_id)
        target = self._target(actor, target_id, event)
        if not target.pending:
            self._refuse(
                InvalidInput("this user is not waiting for approval"), event, actor, target
            )
        return target

    def approve(self, actor: User, target_id: int, password: str) -> User:
        target = self._pending_target(actor, target_id, password, AuditAction.USER_APPROVED)
        target.pending = False
        self._log(AuditAction.USER_APPROVED, actor, target)
        return target

    def reject(self, actor: User, target_id: int, password: str) -> None:
        target = self._pending_target(actor, target_id, password, AuditAction.USER_REJECTED)
        self._log(AuditAction.USER_REJECTED, actor, target)
        self.users.delete(target)

    def delete_user(self, actor: User, target_id: int, password: str) -> None:
        event = AuditAction.USER_DELETED
        actor, locked = self._dangerous(actor, password, event, target_id)
        target = self._target(actor, target_id, event)
        self._target_not_self(actor, target, event)
        self._guard_last_admin(actor, target, locked, event)
        self._log(event, actor, target)
        self.users.delete(target)
