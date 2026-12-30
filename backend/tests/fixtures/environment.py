"""A clean environment for every test, and a factory of explicit settings."""

import base64
import os

import pytest

from robodocs.config import Settings, use_settings

SECRET_KEY = base64.urlsafe_b64encode(bytes(range(32))).decode()
PREFIXES = ("RAG_", "ROBODOCS_")
OWN_NAMES = ("APP_SECRET_KEY", "APP_DB_PATH")


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in list(os.environ):
        if name.startswith(PREFIXES) or name in OWN_NAMES:
            monkeypatch.delenv(name)
    monkeypatch.setenv("ROBODOCS_MODELS_BACKEND", "fake")
    use_settings(None)
    yield
    use_settings(None)


@pytest.fixture
def make_settings(tmp_path):
    def make(accounts: bool = False, **groups: dict) -> Settings:
        defaults = {
            "paths": {"data": tmp_path / "data", "app_db": ":memory:"},
            "results": {"registry": tmp_path / "results" / "registry.csv"},
            "logging": {
                "query_log": tmp_path / "logs" / "queries.jsonl",
                "request_log": tmp_path / "logs" / "app.log",
            },
        }
        if accounts:
            defaults["auth"] = {
                "auth_mode": "accounts",
                "secret_key": SECRET_KEY,
                "cookie_secure": False,
            }
        merged = {name: {**defaults.get(name, {}), **groups.get(name, {})} for name in defaults}
        merged.update({name: values for name, values in groups.items() if name not in merged})
        return Settings.load(env_file=None, **merged)

    return make
