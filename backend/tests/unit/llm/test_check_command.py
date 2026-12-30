"""The check command fails when a model server does not answer."""

from types import SimpleNamespace

import pytest

from robodocs.llm import check


@pytest.mark.parametrize(("healthy", "code"), [(True, 0), (False, 1)])
def test_the_exit_code_shows_whether_the_chat_model_answers(monkeypatch, healthy, code):
    clients = SimpleNamespace(
        embedder=SimpleNamespace(embed_query=lambda text: [0.0]),
        reranker=SimpleNamespace(score=lambda query, passages: [0.5, 0.1]),
        chat=SimpleNamespace(is_healthy=lambda: healthy),
        close=lambda: None,
    )
    monkeypatch.setattr(check, "build_model_clients", lambda *args, **kwargs: clients)
    assert check.main() == code
