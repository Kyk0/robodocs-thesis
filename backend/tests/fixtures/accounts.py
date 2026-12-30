"""People for the account tests: users and admins with their own client and password."""

from dataclasses import dataclass

import pyotp
import pytest
from fastapi.testclient import TestClient

from fixtures.app import Running
from robodocs.server.users.service import UserService
from robodocs.storage.sql.models import ADMIN
from robodocs.storage.sql.repositories.audit import AuditRepository

PASSWORD = "correct horse battery"
TOTP_STEP_S = 30


@dataclass
class Person:
    app: Running
    client: TestClient
    username: str
    password: str = PASSWORD
    secret: str | None = None

    def code(self) -> str:
        self.app.clock.advance(TOTP_STEP_S)
        return pyotp.TOTP(self.secret).at(self.app.clock())

    def login(self, password: str | None = None):
        reply = self.client.post(
            "/api/auth/login",
            json={"username": self.username, "password": password or self.password},
        )
        if self.secret and reply.status_code == 200 and reply.json().get("two_factor_required"):
            reply = self.client.post(
                "/api/auth/2fa",
                json={"pending_token": reply.json()["pending_token"], "code": self.code()},
            )
        return reply

    def turn_on_two_factor(self) -> list[str]:
        secret = self.client.post("/api/auth/2fa/enroll").json()["secret"]
        self.app.clock.advance(TOTP_STEP_S)
        code = pyotp.TOTP(secret).at(self.app.clock())
        reply = self.client.post("/api/auth/2fa/confirm", json={"code": code})
        assert reply.status_code == 200, reply.text
        self.secret = secret
        return reply.json()["recovery_codes"]


def add_user(app: Running, username: str, role: str = "user", pending: bool = False) -> Person:
    store = app.state.accounts
    with store.scope() as db:
        user = UserService(db, store.hasher).create_user(username, PASSWORD)
        user.role = role
        user.pending = pending
    return Person(app, app.new_client(), username)


def signed_in(app: Running, username: str = "alice", role: str = "user") -> Person:
    person = add_user(app, username, role)
    assert person.login().status_code == 200
    return person


def signed_in_admin(app: Running, username: str = "boss") -> Person:
    admin = signed_in(app, username, ADMIN)
    admin.turn_on_two_factor()
    return admin


def audit_events(app: Running) -> list[tuple[str, str | None, str | None]]:
    with app.state.accounts.scope() as db:
        rows = AuditRepository(db).latest(limit=1000)
    return [(r.event, r.actor_name, r.target_name) for r in reversed(rows)]


@pytest.fixture
def accounts_app(start_app) -> Running:
    return start_app(accounts=True)
