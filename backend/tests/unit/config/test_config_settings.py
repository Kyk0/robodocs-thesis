"""Typed settings: defaults, bad values named by their variable, and explicit overrides."""

import pytest

from robodocs.config import Settings, SettingsError, env_names, get_settings, use_settings
from robodocs.config.settings import GROUPS


def load(**groups):
    return Settings.load(env_file=None, **groups)


def test_defaults_load_without_any_environment():
    settings = load()
    assert settings.server.host == "127.0.0.1"
    assert settings.rag.top_k == 6
    assert settings.auth.auth_mode == "code"
    assert settings.limits.max_question_chars == 4000
    assert settings.overridden() == []


def test_a_value_out_of_range_is_rejected_with_the_environment_variable_name():
    with pytest.raises(SettingsError, match=r"RAG_TOP_K: .*greater than or equal to 1"):
        load(rag={"top_k": 0})


def test_every_problem_is_listed_at_once():
    with pytest.raises(SettingsError) as error:
        load(rag={"top_k": 0}, server={"port": 70000})
    assert "RAG_TOP_K" in str(error.value)
    assert "RAG_PORT" in str(error.value)


def test_a_bad_value_in_the_environment_names_its_variable(monkeypatch):
    monkeypatch.setenv("RAG_PORT", "not-a-port")
    with pytest.raises(SettingsError, match="RAG_PORT"):
        load()


def test_a_field_with_an_alias_reports_the_alias_name():
    with pytest.raises(SettingsError, match="APP_SECRET_KEY"):
        load(auth={"secret_key": "too short"})


def test_explicit_values_beat_the_environment(monkeypatch):
    monkeypatch.setenv("RAG_TOP_K", "2")
    assert load().rag.top_k == 2
    assert load(rag={"top_k": 3}).rag.top_k == 3


def test_an_empty_environment_variable_keeps_the_default(monkeypatch):
    monkeypatch.setenv("RAG_TOP_K", "")
    assert load().rag.top_k == 6


def test_overridden_lists_variable_names_and_never_values(monkeypatch):
    monkeypatch.setenv("RAG_TOP_K", "2")
    monkeypatch.setenv("RAG_ACCESS_CODE", "a-very-secret-code")
    names = load().overridden()
    assert names == ["RAG_ACCESS_CODE", "RAG_TOP_K"]
    assert "a-very-secret-code" not in repr(load())


def test_a_comma_list_drops_blanks_and_duplicates(monkeypatch):
    monkeypatch.setenv("RAG_CORS_ORIGINS", "https://a.test, ,https://b.test,https://a.test")
    assert load().server.cors_origins == ("https://a.test", "https://b.test")


def test_unknown_groups_and_unknown_fields_are_refused():
    with pytest.raises(ValueError, match="unknown settings group"):
        load(nope={})
    with pytest.raises(ValueError, match="no field 'nope'"):
        load(rag={"nope": 1})


def test_env_names_map_every_variable_to_its_group_and_field():
    names = env_names()
    assert names["RAG_TOP_K"] == "rag.top_k"
    assert names["RAG_LLM_URL"] == "llm.url"
    assert names["APP_SECRET_KEY"] == "auth.secret_key"
    assert names["APP_DB_PATH"] == "paths.app_db"
    assert len(names) == sum(len(group.model_fields) for group in GROUPS.values())


def test_listening_beyond_localhost_needs_an_access_code():
    exposed = load(server={"host": "0.0.0.0"})
    with pytest.raises(SettingsError, match="RAG_ACCESS_CODE"):
        exposed.server.check_exposure()
    load(server={"host": "0.0.0.0", "access_code": "x" * 12}).server.check_exposure()
    load().server.check_exposure()


def test_an_access_code_shorter_than_twelve_characters_is_rejected():
    with pytest.raises(SettingsError, match="RAG_ACCESS_CODE"):
        load(server={"access_code": "short"})


def test_accounts_mode_needs_the_secret_key():
    with pytest.raises(SettingsError, match="APP_SECRET_KEY"):
        load(auth={"auth_mode": "accounts"})


def test_the_idle_timeout_may_not_exceed_the_absolute_timeout():
    with pytest.raises(SettingsError, match="RAG_SESSION_IDLE_SECONDS"):
        load(auth={"session_idle_seconds": 7200, "session_absolute_seconds": 3600})


def test_thinking_may_not_allow_fewer_tokens_than_plain_answers():
    with pytest.raises(SettingsError, match="RAG_THINKING_MAX_TOKENS"):
        load(generation={"max_tokens": 2000, "thinking_max_tokens": 1000})


def test_use_settings_sets_what_get_settings_returns_and_none_resets_it():
    chosen = load(rag={"top_k": 3})
    use_settings(chosen)
    assert get_settings() is chosen
    use_settings(None)
    assert get_settings() is not chosen
