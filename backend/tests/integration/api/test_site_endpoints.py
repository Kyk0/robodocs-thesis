"""Read-only site data over HTTP: health, settings, statistics, chunks, examples, results."""

import json

import pytest


def test_health_is_ok_when_the_index_has_chunks_and_the_model_server_answers(running):
    reply = running.client.get("/health")
    assert reply.status_code == 200
    assert reply.json() == {
        "status": "ok",
        "index": True,
        "llm": True,
        "chunks": 4,
        "auth_mode": "code",
        "signup": False,
    }


def test_health_is_a_503_with_the_same_body_when_the_model_server_is_down(running):
    running.model_server.up = False
    reply = running.client.get("/health")
    assert reply.status_code == 503
    assert reply.json()["status"] == "down"
    assert reply.json()["llm"] is False
    assert reply.json()["index"] is True


def test_health_is_a_503_when_the_index_is_empty(start_app):
    reply = start_app(docs=[]).client.get("/health")
    assert reply.status_code == 503
    assert reply.json()["index"] is False


def test_settings_list_defaults_ranges_limits_and_stacks(running):
    body = running.client.get("/api/settings").json()
    assert body["rag_defaults"] == {"rag": True, "top_k": 6}
    assert body["limits"]["question_chars"] == 4000
    assert "ROS 2 Jazzy" in body["stacks"]
    assert body["ranges"]["top_k"][0] == 1


def test_stats_count_the_chunks_by_document_type(running):
    body = running.client.get("/api/stats").json()
    assert body["chunks"] == 4
    assert body["doc_types"] == {"guide": 3, "release_notes": 1}
    assert body["top_k"] == 6


def test_stats_keep_what_the_index_file_records_about_each_source(start_app, tmp_path):
    app = start_app()
    info = {"sources": {"ros2": {"label": "ROS 2 Jazzy", "repo": "https://github.com/x/y"}}}
    path = app.state.settings.paths.index_info
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(info))
    source = app.client.get("/api/stats").json()["sources"]["ros2"]
    assert source["repo"] == "https://github.com/x/y"
    assert source["chunks"] >= 1


def test_chunks_are_browsed_by_words_and_source(running):
    everything = running.client.get("/api/chunks").json()
    assert everything["total"] == 4
    found = running.client.get("/api/chunks", params={"q": "spin_once"}).json()
    assert found["total"] >= 1
    assert all("spin_once" in (c["title"] + c["text"]).lower() for c in found["items"])
    one_source = running.client.get("/api/chunks", params={"source": "isaaclab"}).json()
    assert {c["source"] for c in one_source["items"]} == {"isaaclab"}


def test_chunks_are_paged_and_the_page_size_is_capped(running):
    page = running.client.get("/api/chunks", params={"limit": 2, "offset": 3}).json()
    assert page["total"] == 4
    assert len(page["items"]) == 1
    assert running.client.get("/api/chunks", params={"limit": 201}).status_code == 400
    assert running.client.get("/api/chunks", params={"offset": -1}).status_code == 400


def test_examples_are_groups_of_questions_per_tool(running):
    body = running.client.get("/api/examples").json()
    assert body["groups"]
    first = body["groups"][0]["examples"][0]
    assert first["question"]
    assert first["stack"]


def test_stack_hint_proposes_the_stack_a_question_names(running):
    reply = running.client.get(
        "/api/stack-hint", params={"q": "On Humble, how do I set QoS?", "stack": "ROS 2 Jazzy"}
    )
    assert reply.json() == {"stack": "ROS 2 Humble"}
    quiet = running.client.get("/api/stack-hint", params={"q": "How do I set QoS?"})
    assert quiet.json() == {"stack": None}


@pytest.mark.parametrize(
    ("params", "status"),
    [({"q": ""}, 400), ({"q": "x" * 4001}, 413), ({"q": "q", "stack": "Windows 95"}, 400)],
)
def test_stack_hint_checks_its_input(running, params, status):
    assert running.client.get("/api/stack-hint", params=params).status_code == status


def test_the_ops_metrics_and_prometheus_text_are_open_on_a_local_server(running):
    running.client.post("/api/retrieve", json={"question": "spin_once"})
    ops = running.client.get("/api/ops-metrics")
    assert ops.status_code == 200
    assert {"requests", "answers", "guard", "errors", "latency_ms"} <= set(ops.json())
    text = running.client.get("/metrics")
    assert text.status_code == 200
    assert text.headers["content-type"].startswith("text/plain")
    assert "chunks" in text.text


def test_without_a_registry_the_results_pages_show_the_final_runs_only(running):
    bundles = running.client.get("/api/results/bundles").json()["bundles"]
    assert {b["split"] for b in bundles} == {"test"}
    names = {b["bundle"] for b in bundles}
    rows = running.client.get("/api/results/paired").json()["rows"]
    assert rows and all({r["a_bundle"], r["b_bundle"]} <= names for r in rows)


def test_an_unknown_result_bundle_is_a_404(running):
    assert running.client.get("/api/results/bundles/nothing").status_code == 404


def test_a_result_bundle_name_cannot_climb_out_of_the_results_folder(running):
    assert running.client.get("/api/results/bundles/..%2F..%2Fetc").status_code in (404, 422)


def test_the_metrics_count_a_stopped_model_and_a_full_queue(start_app, capsys):
    app = start_app(limits={"max_concurrent": 1, "max_queue": 0})
    question = {"question": "How do I process one callback?"}
    app.model_server.up = False
    assert app.client.post("/api/ask", json=question).status_code == 503
    app.model_server.up = True
    with app.state.gate:
        assert app.client.post("/api/ask", json=question).status_code == 503
    log = app.state.settings.logging.request_log
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(capsys.readouterr().out)
    metrics = app.client.get("/api/ops-metrics").json()
    assert metrics["llm_asleep"] == 1
    assert metrics["guard"]["by_kind"]["busy"] == 1
