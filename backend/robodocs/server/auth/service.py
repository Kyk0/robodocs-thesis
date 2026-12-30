"""Sign-in, sessions and a user's own second factor."""

import hashlib
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from robodocs.server.auth import totp
from robodocs.server.auth.passwords import PasswordHasher
from robodocs.server.common.exceptions import (
    AccountError,
    Conflict,
    InvalidInput,
    NotAllowed,
    ReauthFailed,
)
from robodocs.server.users.events import AuditAction
from robodocs.server.users.service import UserService
from robodocs.storage.sql.models import AuthSession, User
from robodocs.storage.sql.repositories.audit import AuditRepository
from robodocs.storage.sql.repositories.sessions import SessionRepository, TwoFactorRepository
from robodocs.storage.sql.repositories.users import UserRepository

USER_AGENT_CHARS = 120
BAD_LOGIN = "wrong username or password"
BAD_CODE = "wrong code"
PENDING = "your account is waiting for an admin's approval"


class LoginFailed(AccountError):
    code = "login_failed"


@dataclass(frozen=True)
class SessionPolicy:
    max_failures: int = 5
    lockout_seconds: float = 900
    idle_seconds: float = 1800
    absolute_seconds: float = 43_200
    pending_seconds: float = 300


@dataclass(frozen=True)
class SignedIn:
    token: str | None = None
    pending_token: str | None = None
    password_change_required: bool = False


@dataclass(frozen=True)
class Caller:
    id: int
    username: str
    role: str
    totp_enabled: bool
    must_change_password: bool
    disabled: bool
    token_hash: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class AuthService:
    def __init__(
        self,
        session: Session,
        box: totp.SecretBox | None,
        hasher: PasswordHasher | None = None,
        policy: SessionPolicy = SessionPolicy(),
        clock: Callable[[], float] = time.time,
    ):
        self.session = session
        self.box = box
        self.hasher = hasher or PasswordHasher()
        self.policy = policy
        self.clock = clock
        self.users = UserRepository(session)
        self.sessions = SessionRepository(session)
        self.two_factor = TwoFactorRepository(session)
        self.audit = AuditRepository(session)

    def _user_service(self) -> UserService:
        return UserService(
            self.session,
            self.hasher,
            self.clock,
            self.policy.max_failures,
            self.policy.lockout_seconds,
        )

    def _log(self, event: AuditAction, user: User | None) -> None:
        name = user.username if user is not None else None
        self.audit.record(
            event,
            ts=self.clock(),
            user_id=user.id if user is not None else None,
            actor_id=user.id if user is not None else None,
            actor_name=name,
            target_name=name,
        )

    def _issue(self, user: User, kind: str, lifetime: float, user_agent: str | None) -> str:
        token, now = secrets.token_urlsafe(32), self.clock()
        self.sessions.add(
            AuthSession(
                token_hash=token_hash(token),
                user_id=user.id,
                kind=kind,
                created=now,
                expires=now + lifetime,
                last_seen=now,
                user_agent=user_agent[:USER_AGENT_CHARS] if user_agent else None,
            )
        )
        return token

    def _fail(self, user: User, message: str) -> None:
        user.failed_logins += 1
        if user.failed_logins >= self.policy.max_failures:
            user.locked_until = self.clock() + self.policy.lockout_seconds
            self.users.end_sessions(user)
            self._log(AuditAction.LEGACY_ACCOUNT_LOCKED, user)
        else:
            self._log(AuditAction.LOGIN_FAILED, user)
        raise LoginFailed(message)

    def _usable(self, user: User | None) -> bool:
        return user is not None and not user.disabled and user.locked_until <= self.clock()

    def _open_session(self, user: User, user_agent: str | None) -> SignedIn:
        user.failed_logins = 0
        user.locked_until = 0
        self._log(AuditAction.LOGIN_OK, user)
        token = self._issue(user, "session", self.policy.absolute_seconds, user_agent)
        return SignedIn(token=token, password_change_required=user.must_change_password)

    def login(self, username: str, password: str, user_agent: str | None = None) -> SignedIn:
        user = self.users.by_username(username)
        if not self._usable(user):
            self.hasher.burn_time(password)
            self._log(AuditAction.LOGIN_REFUSED, user)
            raise LoginFailed(BAD_LOGIN)
        expired = user.password_expired(self.clock())
        if not self.hasher.verify(user.password_hash, password) or expired:
            self._fail(user, BAD_LOGIN)
        if user.pending:
            self._log(AuditAction.LOGIN_REFUSED, user)
            raise LoginFailed(PENDING)
        if user.has_two_factor:
            self._log(AuditAction.LOGIN_2FA_PENDING, user)
            pending = self._issue(user, "pending", self.policy.pending_seconds, user_agent)
            return SignedIn(pending_token=pending)
        return self._open_session(user, user_agent)

    def second_factor(
        self,
        pending_token: str,
        code: str | None = None,
        recovery_code: str | None = None,
        user_agent: str | None = None,
    ) -> SignedIn:
        now = self.clock()
        pending = self.sessions.get(token_hash(pending_token), "pending")
        if pending is None or pending.expires <= now:
            raise LoginFailed("login expired, start again")
        user = self.users.get(pending.user_id)
        if not self._usable(user) or not user.has_two_factor:
            raise LoginFailed(BAD_CODE)
        if code is not None:
            ok = self._check_code(user, code)
        else:
            ok = self.two_factor.use_recovery_code(
                user.id, totp.hash_recovery_code(recovery_code or ""), now
            )
        if not ok:
            self._fail(user, BAD_CODE)
        self.sessions.remove(pending)
        if code is None:
            self._log(AuditAction.RECOVERY_CODE_USED, user)
        return self._open_session(user, user_agent)

    def _check_code(self, user: User, code: str, enabled: bool = True) -> bool:
        row = self.two_factor.get(user.id)
        if row is None or row.enabled != enabled or self.box is None:
            return False
        secret = self.box.open(row.secret, str(user.id))
        step = totp.matching_step(secret, code, self.clock())
        if step is None or step <= row.last_step:
            return False
        row.last_step = step
        return True

    def caller(self, token: str | None) -> Caller | None:
        if not token:
            return None
        now, hashed = self.clock(), token_hash(token)
        row = self.sessions.get(hashed, "session")
        if row is None:
            return None
        if row.expires <= now or row.last_seen + self.policy.idle_seconds <= now:
            self.sessions.remove(row)
            return None
        user = self.users.get(row.user_id)
        if user is None or user.disabled:
            return None
        row.last_seen = now
        return Caller(
            id=user.id,
            username=user.username,
            role=user.role,
            totp_enabled=user.has_two_factor,
            must_change_password=user.must_change_password,
            disabled=user.disabled,
            token_hash=hashed,
        )

    def logout(self, caller: Caller) -> None:
        row = self.sessions.get(caller.token_hash, "session")
        if row is not None:
            self.sessions.remove(row)
            self._log(AuditAction.LOGOUT, self.users.get(caller.id))

    def change_password(self, caller: Caller, current: str, new: str) -> None:
        user = self._user(caller)
        self._user_service().change_password(user, current, new)
        self.users.end_sessions(user, keep=caller.token_hash)

    def _user(self, caller: Caller) -> User:
        user = self.users.get(caller.id)
        if user is None:
            raise NotAllowed("not signed in")
        return user

    def _box(self) -> totp.SecretBox:
        if self.box is None:
            raise totp.SecretKeyError("two-factor login needs APP_SECRET_KEY on the server")
        return self.box

    def enroll_two_factor(self, caller: Caller) -> tuple[str, str]:
        user = self._user(caller)
        if user.has_two_factor:
            raise Conflict("two-factor login is already enabled")
        secret = totp.new_secret()
        self.two_factor.put_secret(user, self._box().seal(secret, str(user.id)))
        return secret, totp.provisioning_uri(secret, user.username)

    def confirm_two_factor(self, caller: Caller, code: str) -> list[str]:
        user = self._user(caller)
        if user.has_two_factor:
            raise Conflict("two-factor login is already enabled")
        if not self._check_code(user, code, enabled=False):
            raise InvalidInput(BAD_CODE)
        self.two_factor.get(user.id).enabled = True
        self.session.expire(user, ["totp"])
        self._log(AuditAction.TWO_FACTOR_ENABLED, user)
        return self._new_recovery_codes(user)

    def renew_recovery_codes(self, caller: Caller, password: str) -> list[str]:
        user = self._user(caller)
        if not user.has_two_factor:
            raise Conflict("two-factor login is off")
        if not self._user_service().confirm_password(user, password):
            self._log(AuditAction.RECOVERY_CODES_RENEW_REFUSED, user)
            raise ReauthFailed("password is wrong")
        self._log(AuditAction.RECOVERY_CODES_RENEWED, user)
        return self._new_recovery_codes(user)

    def disable_two_factor(self, caller: Caller, password: str) -> User:
        user = self._user(caller)
        if not user.has_two_factor:
            raise Conflict("two-factor login is off")
        self._user_service().disable_own_two_factor(user, password)
        return self._user(caller)

    def _new_recovery_codes(self, user: User) -> list[str]:
        codes = totp.new_recovery_codes()
        self.two_factor.replace_recovery_codes(user.id, [totp.hash_recovery_code(c) for c in codes])
        return codes
