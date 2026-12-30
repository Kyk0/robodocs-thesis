"""The HTTP model clients against an httpx.MockTransport: requests, retries and errors."""

import json
import math

import httpx
import pytest

from robodocs.llm import (
    Done,
    EndpointSettings,
    HttpChatModel,
    HttpEmbedder,
    HttpReranker,
    ModelServerResponseError,
    ModelServerUnavailable,
    Token,
)
from robodocs.llm.clients.templates import QWEN3_RERANK

MESSAGES = [{"role": "user", "content": "hi"}]


def endpoint(**changes):
    fields = {"base_url": "http://models.test/", "served_name": "served", "backoff_s": 0}
    return EndpointSettings(**{**fields, **changes})


class Server:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply

    @property
    def transport(self):
        return httpx.MockTransport(self)

    def body(self, index=0):
        return json.loads(self.requests[index].content)


def embeddings(*vectors):
    data = [{"index": i, "embedding": v} for i, v in enumerate(vectors)]
    return httpx.Response(200, json={"data": data})


def sse(*events):
    lines = "".join(f"data: {json.dumps(e) if isinstance(e, dict) else e}\n\n" for e in events)
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=lines)


def delta(text, finish=None):
    return {"choices": [{"delta": {"content": text}, "finish_reason": finish}]}


def test_embedder_normalises_vectors_and_orders_them_by_index():
    reply = httpx.Response(
        200,
        json={
            "data": [
                {"index": 1, "embedding": [0.0, 2.0]},
                {"index": 0, "embedding": [3.0, 4.0]},
            ]
        },
    )
    server = Server(reply)
    embedder = HttpEmbedder(endpoint(), transport=server.transport)
    first, second = embedder.embed_documents(["a", "b"])
    assert first == pytest.approx([0.6, 0.8])
    assert second == pytest.approx([0.0, 1.0])
    assert server.requests[0].url.path == "/v1/embeddings"
    assert server.body()["model"] == "served"


def test_embedder_sends_texts_in_batches():
    server = Server(embeddings([1.0, 0.0], [0.0, 1.0]), embeddings([1.0, 1.0]))
    embedder = HttpEmbedder(endpoint(), batch_size=2, transport=server.transport)
    assert len(embedder.embed_documents(["a", "b", "c"])) == 3
    assert [len(server.body(i)["input"]) for i in range(2)] == [2, 1]


def test_embedder_puts_the_instruction_in_front_of_a_query_only():
    server = Server(embeddings([1.0, 0.0]))
    embedder = HttpEmbedder(endpoint(), query_instruction="Query: ", transport=server.transport)
    embedder.embed_query("how")
    embedder.embed_documents(["doc"])
    assert server.body(0)["input"] == ["Query: how"]
    assert server.body(1)["input"] == ["doc"]


def test_embedder_refuses_an_answer_with_the_wrong_number_of_vectors():
    embedder = HttpEmbedder(endpoint(), transport=Server(embeddings([1.0])).transport)
    with pytest.raises(ModelServerResponseError, match="asked for 2 embeddings, got 1"):
        embedder.embed_documents(["a", "b"])


def test_a_transient_server_error_is_retried_until_it_answers():
    server = Server(httpx.Response(503), embeddings([1.0, 0.0]))
    embedder = HttpEmbedder(endpoint(), transport=server.transport)
    assert embedder.embed_documents(["a"]) == [[1.0, 0.0]]
    assert len(server.requests) == 2


def test_a_server_that_keeps_failing_gives_unavailable_after_all_attempts():
    server = Server(httpx.Response(502))
    embedder = HttpEmbedder(endpoint(retries=2), transport=server.transport)
    with pytest.raises(ModelServerUnavailable) as error:
        embedder.embed_documents(["a"])
    assert error.value.kind == "status"
    assert len(server.requests) == 3


def test_a_client_error_is_not_retried_and_keeps_its_status_code():
    server = Server(httpx.Response(400, text="bad input"))
    embedder = HttpEmbedder(endpoint(), transport=server.transport)
    with pytest.raises(ModelServerResponseError) as error:
        embedder.embed_documents(["a"])
    assert error.value.status_code == 400
    assert "bad input" in str(error.value)
    assert len(server.requests) == 1


def test_a_read_timeout_becomes_unavailable_of_kind_timeout():
    server = Server(httpx.ReadTimeout("slow"))
    embedder = HttpEmbedder(endpoint(retries=1), transport=server.transport)
    with pytest.raises(ModelServerUnavailable) as error:
        embedder.embed_documents(["a"])
    assert error.value.kind == "timeout"
    assert len(server.requests) == 2


def test_an_unreachable_server_becomes_unavailable_of_kind_unreachable():
    server = Server(httpx.ConnectError("refused"))
    embedder = HttpEmbedder(endpoint(retries=0), transport=server.transport)
    with pytest.raises(ModelServerUnavailable) as error:
        embedder.embed_documents(["a"])
    assert error.value.kind == "unreachable"
    assert "http://models.test/v1/embeddings" in str(error.value)


def test_an_answer_that_is_not_json_is_a_response_error():
    embedder = HttpEmbedder(
        endpoint(), transport=Server(httpx.Response(200, text="<html>")).transport
    )
    with pytest.raises(ModelServerResponseError, match="not JSON"):
        embedder.embed_documents(["a"])


def test_the_api_key_is_sent_as_a_bearer_token():
    server = Server(embeddings([1.0]))
    HttpEmbedder(endpoint(api_key="k3y"), transport=server.transport).embed_documents(["a"])
    assert server.requests[0].headers["authorization"] == "Bearer k3y"


def test_health_is_true_only_for_a_200_from_the_health_path():
    up = HttpEmbedder(endpoint(), transport=Server(httpx.Response(200)).transport)
    down = HttpEmbedder(endpoint(), transport=Server(httpx.Response(500)).transport)
    gone = HttpEmbedder(endpoint(), transport=Server(httpx.ConnectError("x")).transport)
    assert (up.is_healthy(), down.is_healthy(), gone.is_healthy()) == (True, False, False)


def test_reranker_returns_scores_in_document_order_and_wraps_the_text():
    reply = httpx.Response(
        200,
        json={
            "results": [{"index": 1, "relevance_score": 0.9}, {"index": 0, "relevance_score": 0.1}]
        },
    )
    server = Server(reply)
    reranker = HttpReranker(
        endpoint(), template=QWEN3_RERANK, instruction="Find docs", transport=server.transport
    )
    assert reranker.score("q", ["first", "second"]) == [0.1, 0.9]
    body = server.body()
    assert "<Instruct>: Find docs" in body["query"]
    assert body["documents"][0].startswith("<Document>: first")
    assert body["top_n"] == 2


def test_reranker_cuts_long_documents_before_wrapping_them():
    reply = httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.5}]})
    server = Server(reply)
    HttpReranker(endpoint(), max_document_chars=5, transport=server.transport).score(
        "q", ["x" * 50]
    )
    assert server.body()["documents"] == ["xxxxx"]


@pytest.mark.parametrize(
    "results",
    [
        [{"index": 0, "relevance_score": 0.5}],
        [{"index": 0, "relevance_score": 0.5}, {"index": 0, "relevance_score": 0.4}],
        [{"index": 0, "relevance_score": 0.5}, {"index": 1, "relevance_score": math.inf}],
    ],
)
def test_reranker_refuses_missing_duplicate_and_infinite_scores(results):
    server = Server(httpx.Response(200, content=json.dumps({"results": results})))
    reranker = HttpReranker(endpoint(), transport=server.transport)
    with pytest.raises(ModelServerResponseError):
        reranker.score("q", ["a", "b"])


def test_chat_streams_tokens_then_one_done_with_finish_reason_and_usage():
    usage = {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 2}}
    server = Server(sse(delta("Hel"), delta("lo", "stop"), usage, "[DONE]"))
    chat = HttpChatModel(endpoint(), transport=server.transport)
    events = list(chat.stream(MESSAGES))
    assert [e.text for e in events if isinstance(e, Token)] == ["Hel", "lo"]
    done = events[-1]
    assert isinstance(done, Done)
    assert done.finish_reason == "stop"
    assert done.usage == {"prompt_tokens": 7, "completion_tokens": 2}


def test_chat_request_asks_for_a_stream_and_lets_call_params_beat_the_defaults():
    server = Server(sse(delta("x", "stop"), "[DONE]"))
    chat = HttpChatModel(
        endpoint(), defaults={"temperature": 0.0, "seed": 1}, transport=server.transport
    )
    chat.complete(MESSAGES, temperature=0.7)
    body = server.body()
    assert body["stream"] is True
    assert body["temperature"] == 0.7
    assert body["seed"] == 1
    assert body["model"] == "served"
    assert body["messages"] == MESSAGES


def test_chat_counts_hidden_reasoning_without_putting_it_in_the_answer():
    thinking = {"choices": [{"delta": {"reasoning_content": "let me think"}}]}
    server = Server(sse(thinking, delta("Answer", "stop"), "[DONE]"))
    text, done = HttpChatModel(endpoint(), transport=server.transport).complete(MESSAGES)
    assert text == "Answer"
    assert done.reasoning_chars == len("let me think")


def test_chat_refuses_an_answer_that_is_not_an_event_stream():
    server = Server(httpx.Response(200, json={"choices": []}))
    chat = HttpChatModel(endpoint(), transport=server.transport)
    with pytest.raises(ModelServerResponseError, match="not an event stream"):
        chat.complete(MESSAGES)


def test_chat_turns_an_error_event_in_the_stream_into_a_response_error():
    server = Server(sse(delta("partial"), {"error": {"message": "out of memory"}}))
    chat = HttpChatModel(endpoint(), transport=server.transport)
    with pytest.raises(ModelServerResponseError, match="out of memory"):
        chat.complete(MESSAGES)


def test_chat_retries_before_the_stream_starts():
    server = Server(httpx.Response(429), sse(delta("ok", "stop"), "[DONE]"))
    text, _ = HttpChatModel(endpoint(), transport=server.transport).complete(MESSAGES)
    assert text == "ok"
    assert len(server.requests) == 2


def test_a_connection_lost_in_the_middle_of_the_answer_is_unavailable():
    class Broken(httpx.SyncByteStream):
        def __iter__(self):
            yield b'data: {"choices": [{"delta": {"content": "a"}}]}\n\n'
            raise httpx.ReadError("connection reset")

    reply = httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=Broken())
    chat = HttpChatModel(endpoint(), transport=Server(reply).transport)
    with pytest.raises(ModelServerUnavailable, match="connection lost"):
        chat.complete(MESSAGES)


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"base_url": "ftp://x"}, "http:// or https://"),
        ({"served_name": ""}, "served_name"),
        ({"deadline_s": 0}, "positive"),
        ({"retries": -1}, "not be negative"),
    ],
)
def test_endpoint_settings_reject_bad_values(fields, message):
    with pytest.raises(ValueError, match=message):
        endpoint(**fields)


def test_endpoint_base_url_loses_its_trailing_slash():
    assert endpoint(base_url="http://x.test/api/").base_url == "http://x.test/api"


def _fits(limit):
    def server(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if any(len(body["query"]) + len(d) > limit for d in body["documents"]):
            message = "This model's maximum context length is 2048 tokens. Your input is too long."
            return httpx.Response(400, json={"error": {"message": message}})
        results = [{"index": i, "relevance_score": 0.5} for i in range(len(body["documents"]))]
        return httpx.Response(200, json={"results": results})

    return server


def _reranker(server, **changes):
    fields = {"transport": httpx.MockTransport(server), "max_input_tokens": 100}
    return HttpReranker(endpoint(), chars_per_token=2.0, **{**fields, **changes})


def test_reranker_sends_an_input_that_fits_unchanged_byte_for_byte():
    seen = []

    def server(request):
        seen.append(request.content)
        return _fits(10_000)(request)

    reranker = _reranker(server)
    reranker.score("what is a timer?", ["first passage", "second passage"])
    assert len(seen) == 1
    body = json.loads(seen[0])
    assert body["query"] == "what is a timer?"
    assert body["documents"] == ["first passage", "second passage"]


def test_reranker_cuts_a_passage_the_server_refuses_for_length_and_keeps_the_others():
    seen = []

    def server(request):
        seen.append(json.loads(request.content))
        return _fits(200)(request)

    reranker = _reranker(server)
    assert reranker.score("q", ["short", "x" * 5000, "also short"]) == [0.5, 0.5, 0.5]
    sent = [b["documents"] for b in seen if len(b["documents"]) == 1]
    assert ["short"] in sent
    assert ["also short"] in sent
    assert all(len(d) <= 200 for batch in sent for d in batch if d != "x" * 5000)
    assert any(0 < len(d[0]) < 5000 for d in sent if d[0].startswith("xx"))


def test_reranker_cuts_an_over_long_query_too():
    reranker = _reranker(_fits(150))
    assert reranker.score("FATAL: " + "y" * 4000, ["a passage"]) == [0.5]


def test_reranker_gives_up_on_a_pair_that_cannot_be_cut_to_fit():
    reranker = _reranker(_fits(5))
    with pytest.raises(ModelServerResponseError):
        reranker.score("q" * 100, ["d" * 100])


def test_reranker_does_not_cut_for_other_client_errors():
    seen = []

    def server(request):
        seen.append(request)
        return httpx.Response(400, json={"error": "bad field"})

    with pytest.raises(ModelServerResponseError):
        _reranker(server).score("q", ["a", "b"])
    assert len(seen) == 1


def test_reranker_with_no_token_limit_never_cuts():
    seen = []

    def server(request):
        seen.append(request)
        return _fits(10)(request)

    with pytest.raises(ModelServerResponseError):
        _reranker(server, max_input_tokens=0).score("q", ["x" * 500])
    assert len(seen) == 1
