"""Questions and answers over HTTP: ask, stream, retrieve, compare, ratings and pages."""

import json

import pytest

from robodocs.llm import ModelServerUnavailable

QUESTION = {"question": "rclpy spin_once callback", "stack": "ROS 2 Jazzy"}


def events(reply):
    return [json.loads(line) for line in reply.text.splitlines()]


def test_ask_returns_the_answer_with_html_sources_and_checks(running):
    reply = running.client.post("/api/ask", json=QUESTION)
    assert reply.status_code == 200
    body = reply.json()
    assert body["answer"] == "This is a fake answer [1]."
    assert body["answer_html"] == '<p>This is a fake answer <a href="#a1">[1]</a>.</p>\n'
    assert body["answer_id"]
    assert body["hits"][0]["n"] == 1
    assert body["verify"]["valid_citations"] == [1]
    assert body["ms"]["total"] >= 0
    assert body["usage"]["completion_tokens"] > 0


def test_ask_searches_only_the_sources_of_the_chosen_stack(running):
    jazzy = running.client.post("/api/ask", json=QUESTION).json()
    humble = running.client.post("/api/ask", json={**QUESTION, "stack": "ROS 2 Humble"}).json()
    assert {h["source"] for h in jazzy["hits"]} == {"ros2"}
    assert {h["source"] for h in humble["hits"]} == {"ros2-humble"}


def test_release_notes_are_searched_only_for_questions_about_versions(running):
    plain = running.client.post("/api/retrieve", json={"question": "callback behaviour"})
    asked = running.client.post(
        "/api/retrieve", json={"question": "what changed callback behaviour"}
    )
    assert "release_notes" not in {h["doc_type"] for h in plain.json()["hits"]}
    assert "release_notes" in {h["doc_type"] for h in asked.json()["hits"]}


def test_a_closed_book_question_gets_no_sources(running):
    body = running.client.post("/api/ask", json={**QUESTION, "rag": {"rag": False}}).json()
    assert body["rag"] is False
    assert body["hits"] == []
    assert body["answer_html"] == "<p>This is a fake answer [1].</p>\n"


def test_the_model_is_asked_with_the_excerpts_in_its_prompt(running):
    running.client.post("/api/ask", json=QUESTION)
    messages, _ = running.chat.calls[0]
    assert "Use rclpy.spin_once to process one callback." in messages[-1]["content"]
    assert "Question: rclpy spin_once callback" in messages[-1]["content"]


def test_a_follow_up_with_history_is_rewritten_before_the_search(running):
    def answer(messages):
        if "Conversation so far" in messages[-1]["content"]:
            return "Standalone question: rclpy spin_once callback"
        return "This is a fake answer [1]."

    running.chat.answer = answer
    history = [{"question": "How do I process callbacks?", "answer": "Use spin."}]
    body = {**QUESTION, "question": "and once?", "history": history}
    reply = running.client.post("/api/ask", json=body)
    assert reply.status_code == 200
    assert reply.json()["followup"]["standalone"] == "rclpy spin_once callback"
    assert reply.json()["hits"][0]["source"] == "ros2"


def test_the_stream_sends_sources_then_tokens_then_done(running):
    reply = running.client.post("/api/ask/stream", json=QUESTION)
    assert reply.headers["content-type"].startswith("application/x-ndjson")
    lines = events(reply)
    kinds = [line["event"] for line in lines]
    assert kinds[0] == "sources"
    assert kinds[-1] == "done"
    assert set(kinds[1:-1]) == {"token"}
    text = "".join(line["text"] for line in lines if line["event"] == "token")
    assert text == lines[-1]["answer"]
    assert lines[-1]["answer_id"]
    assert lines[0]["hits"][0]["n"] == 1


def test_an_error_in_the_middle_of_a_stream_is_its_last_line(running):
    def explode(_messages):
        raise ModelServerUnavailable("gone", url="http://x")

    running.chat.answer = explode
    lines = events(running.client.post("/api/ask/stream", json=QUESTION))
    assert [line["event"] for line in lines] == ["sources", "error"]
    assert lines[-1]["kind"] == "llm_down"
    assert lines[-1]["code"] == "llm_unavailable"


def test_a_model_that_is_down_is_a_503_with_a_code_before_anything_is_sent(running):
    running.model_server.up = False
    for path in ("/api/ask", "/api/ask/stream", "/api/ask/compare"):
        reply = running.client.post(path, json=QUESTION)
        assert reply.status_code == 503
        assert reply.json()["code"] == "llm_unavailable"


def test_retrieval_works_while_the_model_is_down(running):
    running.model_server.up = False
    reply = running.client.post("/api/retrieve", json=QUESTION)
    assert reply.status_code == 200
    body = reply.json()
    assert body["hits"][0]["source"] == "ros2"
    assert "ros2" in body["retrieval"]["stack_sources"]
    assert "ros2-humble" not in body["retrieval"]["stack_sources"]
    assert body["retrieval"]["prompt"] == "v3"


@pytest.mark.parametrize(
    ("kind", "status", "error_kind"),
    [
        ("timeout", 504, "llm_timeout"),
        ("status", 502, "llm_error"),
        ("unreachable", 503, "llm_down"),
    ],
)
def test_a_failing_model_server_maps_to_a_gateway_status(running, kind, status, error_kind):
    def explode(_messages):
        raise ModelServerUnavailable("failed", url="http://x", kind=kind)

    running.chat.answer = explode
    reply = running.client.post("/api/ask", json=QUESTION)
    assert reply.status_code == status
    assert reply.json()["kind"] == error_kind


def test_an_unexpected_failure_is_a_500_that_leaks_nothing(running, monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(running.state.engine, "retrieve", broken)
    reply = running.client.post("/api/retrieve", json=QUESTION)
    assert reply.status_code == 500
    assert "secret internal detail" not in reply.text
    assert reply.json()["kind"] == "internal"


def test_compare_answers_with_and_without_the_documentation(running):
    body = running.client.post("/api/ask/compare", json=QUESTION).json()
    assert body["rag"]["hits"]
    assert body["no_rag"]["hits"] == []
    assert body["rag"]["answer_id"] != body["no_rag"]["answer_id"]


@pytest.mark.parametrize(
    ("body", "status", "needle"),
    [
        ({"question": ""}, 400, "question"),
        ({"question": "   "}, 400, "empty"),
        ({"question": "q", "colour": "red"}, 400, "colour"),
        ({"question": 42}, 400, "question"),
        ({"question": "q", "stack": "Windows 95"}, 400, "stack"),
        ({"question": "q", "rag": {"top_k": 99}}, 400, "top_k"),
        ({"question": "q", "generation": {"temperature": 5.0}}, 400, "temperature"),
        ({"question": "q", "generation": {"max_tokens": 1}}, 400, "max_tokens"),
        ({"question": "q", "generation": {"model": "no/such-model"}}, 400, "model"),
        ({"question": "q", "debug": "yes"}, 400, "debug"),
    ],
)
def test_a_bad_request_body_is_a_400_that_names_the_field(running, body, status, needle):
    reply = running.client.post("/api/ask", json=body)
    assert reply.status_code == status
    assert needle in reply.json()["error"]


def test_a_question_over_the_limit_is_a_413_that_names_the_limit_sr03(start_app):
    app = start_app(limits={"max_question_chars": 50})
    reply = app.client.post("/api/ask", json={"question": "x" * 51})
    assert reply.status_code == 413
    assert "limit is 50" in reply.json()["error"]


def test_a_request_body_over_the_limit_is_a_413_sr03(start_app):
    app = start_app(limits={"max_body_bytes": 200})
    reply = app.client.post("/api/ask", json={"question": "x" * 300})
    assert reply.status_code == 413


def test_a_body_that_is_not_json_by_content_type_is_a_415(running):
    reply = running.client.post(
        "/api/ask", content=b'{"question": "q"}', headers={"Content-Type": "text/plain"}
    )
    assert reply.status_code == 415


def test_a_rating_of_an_answer_of_this_run_is_accepted_and_logged(running):
    answer_id = running.client.post("/api/ask", json=QUESTION).json()["answer_id"]
    reply = running.client.post(f"/api/answers/{answer_id}/rating", json={"rating": "useful"})
    assert reply.status_code == 200
    assert reply.json()["rating"] == "useful"
    log = running.state.settings.logging.query_log.read_text()
    assert '"event": "rating"' in log


def test_a_rating_of_an_unknown_answer_or_with_a_bad_value_is_refused(running):
    unknown = running.client.post("/api/answers/nope/rating", json={"rating": "useful"})
    assert unknown.status_code == 404
    answer_id = running.client.post("/api/ask", json=QUESTION).json()["answer_id"]
    bad = running.client.post(f"/api/answers/{answer_id}/rating", json={"rating": "meh"})
    assert bad.status_code == 400


def test_every_answer_is_written_to_the_query_log_with_its_hits(running):
    body = running.client.post("/api/ask", json=QUESTION).json()
    line = json.loads(running.state.settings.logging.query_log.read_text().splitlines()[0])
    assert line["answer_id"] == body["answer_id"]
    assert line["question"] == QUESTION["question"]
    assert line["hits"][0]["source"] == "ros2"
    assert line["cited"] == [1]


def test_a_page_of_the_index_is_returned_as_its_text(running):
    page_id = running.client.post("/api/ask", json=QUESTION).json()["pages"][0]["page_id"]
    reply = running.client.get(f"/api/pages/{page_id}")
    assert reply.status_code == 200
    assert "rclpy.spin_once" in reply.json()["text"]
    assert running.client.get("/api/pages/0123456789abcdef").status_code == 404
    assert running.client.get("/api/pages/bad id!").status_code in (400, 404)


def test_the_chat_model_gets_the_site_wide_generation_settings(running):
    running.client.post("/api/ask", json={**QUESTION, "generation": {"temperature": 0.5}})
    _, params = running.chat.calls[0]
    assert params["temperature"] == 0.5
    assert params["seed"] == running.state.settings.generation.seed
