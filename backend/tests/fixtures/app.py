"""The web app on an in-memory index with fake models, driven by FastAPI's TestClient."""

import time
from contextlib import ExitStack
from dataclasses import dataclass, field

import argon2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fixtures.index import DOCS, make_pipeline
from robodocs.llm import FakeChatModel
from robodocs.llm import catalog as model_catalog
from robodocs.main import create_app
from robodocs.server.auth.passwords import PasswordHasher
from robodocs.server.auth.service import AuthService
from robodocs.server.common.state import AccountStore, AppState

CSRF = {"X-Requested-With": "tests"}


class Clock:
    def __init__(self) -> None:
        self.now = time.time()

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@dataclass
class ModelServerStub:
    up: bool = True

    def reachable(self) -> bool:
        return self.up


@dataclass
class Running:
    app: FastAPI
    client: TestClient
    state: AppState
    chat: FakeChatModel
    clock: Clock
    model_server: ModelServerStub
    others: list = field(default_factory=list)

    def new_client(self, csrf: bool = True, address: str | None = None) -> TestClient:
        peer = (address, 50_000) if address else ("testclient", 50_000)
        return TestClient(self.app, headers=CSRF if csrf else {}, client=peer)


@pytest.fixture
def start_app(make_settings, monkeypatch):
    stack = ExitStack()

    def start(docs=None, chat=None, accounts=False, **groups) -> Running:
        settings = make_settings(accounts=accounts, **groups)
        chat = chat or FakeChatModel()
        clock = Clock()
        store = None
        if accounts:
            store = AccountStore(settings)
            cheap = argon2.PasswordHasher(time_cost=1, memory_cost=64, parallelism=1)
            store.hasher = PasswordHasher(
                min_length=settings.auth.min_password_length, hasher=cheap
            )
            store.auth = lambda session: AuthService(
                session, store.box, store.hasher, store.policy, clock=clock
            )
        docs = DOCS if docs is None else docs
        app = create_app(
            settings, engine_factory=lambda: make_pipeline(docs, settings, chat), accounts=store
        )
        client = stack.enter_context(TestClient(app, headers=CSRF))
        stub = ModelServerStub()
        app.state.app.model_server = stub
        return Running(app, client, app.state.app, chat, clock, stub)

    served = [{"model": "Qwen/Qwen3.5-9B", "served": "qwen", "url": "http://llm.test/v1/x"}]
    monkeypatch.setattr(model_catalog, "_cache", {"at": time.time() + 1e9, "models": served})
    with stack:
        yield start


@pytest.fixture
def running(start_app) -> Running:
    return start_app()
