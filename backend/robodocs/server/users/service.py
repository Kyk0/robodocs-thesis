"""Account rules for users: creation, own password, own 2FA."""

import secrets
import time
from collections.abc import Callable

from sqlalchemy.orm import Session

from robodocs.server.auth.passwords import PasswordHasher
from robodocs.server.common.exceptions import (
    Conflict,
    InvalidInput,
    NotAllowed,
    NotFound,
    ReauthFailed,
)
from robodocs.server.users.events import AuditAction
from robodocs.storage.sql.models import ADMIN, USER, User
from robodocs.storage.sql.repositories.audit import AuditRepository
from robodocs.storage.sql.repositories.users import UserRepository

MAX_USERNAME_LENGTH = 64

MAX_FAILURES = 5

LOCKOUT_SECONDS = 900

ONE_TIME_PASSWORD_SECONDS = 72 * 3600

MAX_PENDING = 50


class _Base:
    def __init__(
        self,
        session: Session,
        hasher: PasswordHasher | None = None,
        clock: Callable[[], float] = time.time,
        max_failures: int = MAX_FAILURES,
        lockout_seconds: float = LOCKOUT_SECONDS,
        one_time_password_seconds: float = ONE_TIME_PASSWORD_SECONDS,
    ):
        self.session = session
        self.users = UserRepository(session)
        self.audit = AuditRepository(session)
        self.hasher = hasher or PasswordHasher()
        self.clock = clock
        self.max_failures = max_failures
        self.lockout_seconds = lockout_seconds
        self.one_time_password_seconds = one_time_password_seconds

    def _audit(
        self,
        event: AuditAction,
        actor: User | None,
        target: User | None = None,
        target_id: int | None = None,
        **details,
    ) -> None:
        if target is None and target_id is not None:
            target = self.session.get(User, target_id)
        self.audit.record(
            event,
            ts=self.clock(),
            user_id=target_id if target is None else target.id,
            actor_id=actor.id if actor is not None else None,
            actor_name=actor.username if actor is not None else None,
            target_name=target.username if target is not None else None,
            details=details or None,
        )

    def _new_user(self, username: str, password: str, role: str) -> User:
        username = (username or "").strip().lower()
        if not username or len(username) > MAX_USERNAME_LENGTH:
            raise InvalidInput(f"username must be 1 to {MAX_USERNAME_LENGTH} characters")
        if self.users.by_username(username) is not None:
            raise Conflict("username is taken")
        try:
            password_hash = self.hasher.hash(password or "")
        except ValueError as error:
            raise InvalidInput(str(error)) from None
        return self.users.add(
            User(username=username, password_hash=password_hash, role=role, created_at=self.clock())
        )

    def one_time_password(self, user: User) -> str:
        password = secrets.token_urlsafe(12)
        user.password_hash = self.hasher.hash(password)
        user.must_change_password = True
        user.password_expires_at = self.clock() + self.one_time_password_seconds
        user.failed_logins = 0
        user.locked_until = 0
        return password

    def confirm_password(self, user: User, password: str) -> bool:
        return self._check_password(user, password)

    def _check_password(self, user: User, password: str) -> bool:
        if self.hasher.verify(user.password_hash, password or ""):
            user.failed_logins = 0
            return True
        user.failed_logins += 1
        if user.failed_logins >= self.max_failures:
            user.locked_until = self.clock() + self.lockout_seconds
            self.users.end_sessions(user)
            self._audit(AuditAction.ACCOUNT_LOCKED, user, user)
        return False


class UserService(_Base):
    def create_user(self, username: str, password: str) -> User:
        user = self._new_user(username, password, USER)
        self._audit(AuditAction.USER_CREATED, None, user)
        return user

    def request_account(self, username: str, password: str, note: str | None = None) -> User:
        if self.users.pending_count() >= MAX_PENDING:
            raise NotAllowed("too many sign-up requests are waiting; try again later")
        user = self._new_user(username, password, USER)
        user.pending = True
        user.signup_note = (note or "").strip() or None
        self._audit(AuditAction.SIGNUP_REQUESTED, user, user)
        return user

    def bootstrap_admin(self, username: str, password: str) -> User:
        if self.users.any_admin():
            raise NotAllowed("an admin exists; promote a user from the admin page instead")
        user = self._new_user(username, password, ADMIN)
        self._audit(AuditAction.ADMIN_BOOTSTRAPPED, None, user)
        return user

    def recover(self, username: str, reset_two_factor: bool = False) -> str:
        user = self.users.by_username(username or "")
        if user is None:
            raise NotFound(f"no user {username!r}")
        password = self.one_time_password(user)
        ended = self.users.end_sessions(user)
        self._audit(
            AuditAction.PASSWORD_RESET, None, user, source="command line", sessions_ended=ended
        )
        if reset_two_factor:
            self.users.remove_two_factor(user)
            self._audit(AuditAction.TWO_FACTOR_RESET, None, user, source="command line")
        return password

    def disable_own_two_factor(self, user: User, password: str) -> None:
        self.session.flush()
        user = self.session.get(User, user.id, populate_existing=True)
        reason = None
        if user.is_admin:
            reason = NotAllowed("an admin cannot switch off 2FA")
        elif not self._check_password(user, password):
            reason = ReauthFailed("password is wrong")
        if reason is not None:
            self._audit(AuditAction.TWO_FACTOR_DISABLE_REFUSED, user, user, reason=reason.code)
            raise reason
        self.users.remove_two_factor(user)
        self._audit(AuditAction.TWO_FACTOR_DISABLED, user, user)

    def change_password(self, user: User, current: str, new: str) -> User:
        self.session.flush()
        user = self.session.get(User, user.id, populate_existing=True)
        if not self._check_password(user, current):
            self._audit(AuditAction.PASSWORD_CHANGE_REFUSED, user, user, reason=ReauthFailed.code)
            raise ReauthFailed("current password is wrong")
        if new == current:
            raise InvalidInput("the new password must differ from the old one")
        try:
            user.password_hash = self.hasher.hash(new or "")
        except ValueError as error:
            raise InvalidInput(str(error)) from None
        user.must_change_password = False
        user.password_expires_at = None
        self._audit(AuditAction.PASSWORD_CHANGED, user, user)
        return user
