"""What one running app holds: settings, engine, accounts database, rate limiters."""

import collections
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

import httpx
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from robodocs import logs as obs
from robodocs.config import Settings
from robodocs.server.ask.engine import AnswerEngine
from robodocs.server.auth.passwords import PasswordHasher
from robodocs.server.auth.service import AuthService, SessionPolicy
from robodocs.server.auth.totp import SecretBox
from robodocs.server.common import security, throttle
from robodocs.storage.sql import session as accounts_db

ACCESS_FAILS_PER_MIN = 5
ADMIN_REQUESTS_PER_MIN = 60
SIGNUPS_PER_MIN = 3
LLM_CHECK_CACHE_S = 5
HEALTH_TIMEOUT_S = 3
RATING_IDS_KEPT = 10_000


class AccountStore:
    def __init__(self, settings: Settings, engine: Engine | None = None):
        auth = settings.auth
        self.engine = engine or accounts_db.make_engine(settings.paths.accounts_url)
        self.factory: sessionmaker[Session] = accounts_db.make_session_factory(self.engine)
        key = auth.secret_key.get_secret_value()
        self.box = SecretBox(key) if key else None
        self.hasher = PasswordHasher(min_length=auth.min_password_length)
        self.policy = SessionPolicy(
            max_failures=auth.max_failed_logins,
            lockout_seconds=auth.lockout_seconds,
            idle_seconds=auth.session_idle_seconds,
            absolute_seconds=auth.session_absolute_seconds,
            pending_seconds=auth.pending_seconds,
        )
        self.cookie_secure = auth.cookie_secure
        self._lock = threading.RLock()

    @contextmanager
    def scope(self) -> Iterator[Session]:
        with self._lock, accounts_db.session_scope(self.factory) as session:
            yield session

    def auth(self, session: Session) -> AuthService:
        return AuthService(session, self.box, self.hasher, self.policy)

    def close(self) -> None:
        self.engine.dispose()


class AnswerIds:
    def __init__(self, keep: int = RATING_IDS_KEPT):
        self.keep = keep
        self._ids: collections.OrderedDict[str, None] = collections.OrderedDict()
        self._lock = threading.Lock()

    def add(self, answer_id: str) -> None:
        with self._lock:
            self._ids[answer_id] = None
            while len(self._ids) > self.keep:
                self._ids.popitem(last=False)

    def __contains__(self, answer_id: str) -> bool:
        with self._lock:
            return answer_id in self._ids


class ModelServerCheck:
    def __init__(self, chat_url: str, api_key: str = ""):
        self.url = chat_url.rsplit("/chat/completions", 1)[0] + "/models"
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._at, self._ok = 0.0, False
        self._lock = threading.Lock()

    def reachable(self) -> bool:
        with self._lock:
            if time.monotonic() - self._at <= LLM_CHECK_CACHE_S:
                return self._ok
        try:
            httpx.get(self.url, headers=self.headers, timeout=HEALTH_TIMEOUT_S).raise_for_status()
            ok = True
        except httpx.HTTPError as error:
            ok = False
            obs.log("health_llm_failed", error=type(error).__name__)
        with self._lock:
            self._at, self._ok = time.monotonic(), ok
        return ok


@dataclass
class AppState:
    settings: Settings
    engine: AnswerEngine
    accounts: AccountStore | None
    model_server: ModelServerCheck
    metrics: obs.Metrics = field(default_factory=obs.Metrics)
    answer_ids: AnswerIds = field(default_factory=AnswerIds)
    gate: throttle.Gate = None
    requests: throttle.RateLimiter = None
    questions: security.TokenBucket = None
    access_fails: throttle.RateLimiter = None
    logins: throttle.RateLimiter = None
    admin_requests: throttle.RateLimiter = None
    signups: throttle.RateLimiter = None
    admin_refusals: dict = field(default_factory=dict)

    def __post_init__(self):
        limits, auth = self.settings.limits, self.settings.auth
        self.gate = throttle.Gate(limits.max_concurrent, limits.max_queue, limits.queue_wait_s)
        self.requests = throttle.RateLimiter(limit=limits.rate_limit_per_min)
        self.questions = security.TokenBucket(limits.ask_rate_burst, limits.ask_rate_per_min)
        self.access_fails = throttle.RateLimiter(limit=ACCESS_FAILS_PER_MIN, what="wrong codes")
        self.logins = throttle.RateLimiter(limit=auth.login_attempts_per_min, what="attempts")
        self.admin_requests = throttle.RateLimiter(limit=ADMIN_REQUESTS_PER_MIN, what="requests")
        self.signups = throttle.RateLimiter(limit=SIGNUPS_PER_MIN, what="sign-up requests")

    @property
    def prompt_version(self) -> str:
        prompts = getattr(self.engine, "prompts", None)
        return getattr(prompts, "answer_version", "")

    @property
    def accounts_mode(self) -> bool:
        return self.accounts is not None
