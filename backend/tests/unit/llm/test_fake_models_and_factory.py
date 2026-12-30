"""The deterministic fake models and how the factory chooses between fakes and HTTP clients."""

import math

import pytest

from robodocs import logs
from robodocs.llm import (
    Done,
    FakeChatModel,
    FakeEmbedder,
    FakeReranker,
    HttpChatModel,
    ModelServerResponseError,
    ModelServerUnavailable,
    ModelSettings,
    Token,
    build_model_clients,
)


def test_fake_embedder_gives_the_same_unit_vector_for_the_same_text_in_any_instance():
    first = FakeEmbedder(32).embed_query("spin the node")
    second = FakeEmbedder(32).embed_query("spin the node")
    assert first == second
    assert math.sqrt(sum(x * x for x in first)) == pytest.approx(1.0)


def test_fake_embedder_ignores_case_and_punctuation_and_separates_other_words():
    embedder = FakeEmbedder(64)
    assert embedder.embed_query("Spin, the NODE!") == embedder.embed_query("spin the node")
    assert embedder.embed_query("spin the node") != embedder.embed_query("create a timer")


def test_fake_embedder_adds_the_query_instruction_to_queries_only():
    embedder = FakeEmbedder(64, query_instruction="Query: ")
    assert embedder.embed_query("x") == embedder.embed_documents(["Query: x"])[0]
    assert embedder.embed_query("x") != embedder.embed_documents(["x"])[0]


def test_fake_embedder_needs_at_least_two_dimensions():
    with pytest.raises(ValueError, match="at least 2"):
        FakeEmbedder(1)


def test_fake_reranker_scores_the_share_of_query_words_found_in_the_document():
    scores = FakeReranker().score("spin once callback", ["spin once", "nothing here", "x"])
    assert scores == pytest.approx([2 / 3, 0.0, 0.0])


def test_fake_reranker_uses_a_given_score_for_a_known_document():
    reranker = FakeReranker({"special": 0.25})
    assert reranker.score("anything", ["special", "other"]) == [0.25, 0.0]


def test_fake_chat_streams_words_with_their_spaces_then_done_with_usage():
    chat = FakeChatModel(answer="Use spin [1].")
    events = list(chat.stream([{"role": "user", "content": "how do I spin"}]))
    assert "".join(e.text for e in events if isinstance(e, Token)) == "Use spin [1]."
    done = events[-1]
    assert isinstance(done, Done)
    assert done.finish_reason == "stop"
    assert done.usage["prompt_tokens"] == 4


def test_fake_chat_can_compute_its_answer_from_the_messages_and_records_calls():
    chat = FakeChatModel(answer=lambda messages: messages[-1]["content"].upper())
    text, _ = chat.complete([{"role": "user", "content": "echo me"}], temperature=0.1)
    assert text == "ECHO ME"
    assert chat.calls[0][1] == {"temperature": 0.1}


def test_the_fake_backend_builds_fake_clients_that_are_always_healthy():
    clients = build_model_clients(ModelSettings.from_env())
    assert isinstance(clients.chat, FakeChatModel)
    assert clients.is_healthy() == {"embed": True, "rerank": True, "llm": True}


def test_the_http_backend_without_urls_names_every_missing_variable(monkeypatch):
    monkeypatch.setenv("ROBODOCS_MODELS_BACKEND", "http")
    with pytest.raises(ValueError) as error:
        ModelSettings.from_env()
    for name in ("EMBED", "RERANK", "LLM"):
        assert f"ROBODOCS_MODELS_{name}_BASE_URL" in str(error.value)


def test_a_bad_model_setting_is_reported_with_its_variable_name(monkeypatch):
    monkeypatch.setenv("ROBODOCS_MODELS_RETRIES", "-1")
    with pytest.raises(ValueError, match="ROBODOCS_MODELS_RETRIES"):
        ModelSettings.from_env()


def test_the_http_backend_builds_http_clients_from_the_settings(monkeypatch):
    monkeypatch.setenv("ROBODOCS_MODELS_BACKEND", "http")
    for name in ("EMBED", "RERANK", "LLM"):
        monkeypatch.setenv(f"ROBODOCS_MODELS_{name}_BASE_URL", f"http://{name.lower()}.test")
    settings = ModelSettings.from_env()
    clients = build_model_clients(settings)
    try:
        assert isinstance(clients.chat, HttpChatModel)
        assert clients.chat.settings.base_url == "http://llm.test"
        assert clients.chat.settings.retries == settings.retries
        assert clients.reranker.max_input_tokens == 2048
        assert clients.reranker.chars_per_token == 2.0
    finally:
        clients.close()


@pytest.mark.parametrize(
    ("error", "status", "kind"),
    [
        (ModelServerUnavailable("slow", url="u", kind="timeout"), 504, "llm_timeout"),
        (ModelServerUnavailable("bad", url="u", kind="status"), 502, "llm_error"),
        (ModelServerUnavailable("down", url="u"), 503, "llm_down"),
        (ModelServerResponseError("odd", url="u"), 502, "llm_error"),
    ],
)
def test_model_server_errors_map_to_http_status_and_kind(error, status, kind):
    assert logs.explain(error)[:2] == (status, kind)
