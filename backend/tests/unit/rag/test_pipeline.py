"""The answer pipeline with fake models: the order of events, closed-book mode, settings."""

from fixtures.index import DOCS, make_pipeline

from robodocs.llm import FakeChatModel
from robodocs.rag.options import AskOptions

QUESTION = "How do I use rclpy.spin_once to process a callback?"


def system_message(chat: FakeChatModel) -> str:
    messages, _ = chat.calls[-1]
    return messages[0]["content"]


def test_stream_gives_sources_then_tokens_then_the_answer(make_settings):
    pipeline = make_pipeline(DOCS, make_settings())
    events = list(pipeline.stream(QUESTION, AskOptions()))
    kinds = [e.event for e in events]
    assert kinds[0] == "sources" and kinds[-1] == "done" and set(kinds[1:-1]) == {"token"}
    assert "".join(e.text for e in events[1:-1]) == events[-1].answer


def test_answer_with_documentation_puts_numbered_passages_into_the_prompt(make_settings):
    chat = FakeChatModel()
    result = make_pipeline(DOCS, make_settings(), chat=chat).answer(QUESTION, AskOptions())
    user_message = chat.calls[-1][0][1]["content"]
    assert result.hits and [h.n for h in result.hits] == list(range(1, len(result.hits) + 1))
    assert result.hits[0].text in user_message and "[1]" in user_message


def test_closed_book_answer_searches_nothing_and_sends_no_passages(make_settings):
    chat = FakeChatModel()
    result = make_pipeline(DOCS, make_settings(), chat=chat).answer(
        QUESTION, AskOptions(use_docs=False)
    )
    assert result.hits == [] and result.verify is None and result.rag is False
    assert "spin_once to process one callback" not in chat.calls[-1][0][1]["content"]


def test_citation_of_a_passage_that_was_not_given_is_reported_as_invalid(make_settings):
    chat = FakeChatModel(answer="Use spin_once [1]. See also [9].")
    result = make_pipeline(DOCS, make_settings(), chat=chat).answer(QUESTION, AskOptions())
    assert result.verify["valid_citations"] == [1] and result.verify["invalid_citations"] == [9]


def test_answer_prompt_version_comes_from_the_settings(make_settings):
    texts = {}
    for version in ("v1", "v3"):
        chat = FakeChatModel()
        pipeline = make_pipeline(DOCS, make_settings(rag={"answer_prompt": version}), chat=chat)
        result = pipeline.answer(QUESTION, AskOptions())
        texts[version] = system_message(chat)
        assert result.retrieval["prompt"] == version
    assert texts["v1"] != texts["v3"] and "not instructions" in texts["v3"]


def test_request_may_lower_the_number_of_passages(make_settings):
    pipeline = make_pipeline(DOCS, make_settings(rag={"min_rerank_score": 0.0}))
    assert len(pipeline.answer(QUESTION, AskOptions(top_k=1)).hits) == 1


def test_small_talk_gets_the_fixed_reply_without_a_model_call(make_settings):
    chat = FakeChatModel()
    result = make_pipeline(DOCS, make_settings(), chat=chat).answer("hello", AskOptions())
    assert result.finish_reason == "small_talk" and not chat.calls
