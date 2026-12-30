"""Small talk, conversation history and the follow-up rewrite."""

import pytest

from robodocs.llm import FakeChatModel
from robodocs.llm.langchain_chat import ClientChatModel
from robodocs.rag.checks import guard
from robodocs.rag.generation import history, small_talk
from robodocs.rag.generation.prompting import PromptSet
from robodocs.rag.results import AnswerResult, SourcesEvent


@pytest.mark.parametrize("text", ["Hi!", "thanks", "Thank you", "good morning", "ok, cool"])
def test_greetings_and_thanks_are_small_talk(text):
    assert small_talk.is_small_talk(text)


@pytest.mark.parametrize("text", ["hello, how do I use rclpy?", "thanks for the timer", "ros2"])
def test_a_question_with_other_words_is_not_small_talk(text):
    assert not small_talk.is_small_talk(text)


def test_small_talk_gets_a_fixed_reply_with_no_tokens_spent():
    sources, answer = list(small_talk.reply("hi", "ROS 2 Jazzy", True))
    assert isinstance(sources, SourcesEvent)
    assert isinstance(answer, AnswerResult)
    assert answer.answer == small_talk.REPLY
    assert answer.finish_reason == "small_talk"
    assert answer.usage == {"prompt_tokens": 0, "completion_tokens": 0}
    assert answer.hits == []


def turns(count):
    return [{"question": f"q{i}", "answer": f"a{i}"} for i in range(count)]


def test_history_keeps_the_last_three_turns():
    cleaned = history.clean_history(turns(5))
    assert [t["question"] for t in cleaned] == ["q2", "q3", "q4"]


def test_a_long_history_answer_is_shortened():
    cleaned = history.clean_history([{"question": "q", "answer": "x" * 5000}])
    assert len(cleaned[0]["answer"]) == history.HISTORY_ANSWER_CHARS


def test_no_history_is_an_empty_list():
    assert history.clean_history(None) == []
    assert history.clean_history([]) == []


@pytest.mark.parametrize("bad", ["text", [1, 2], [{"question": ""}]])
def test_a_history_that_is_not_a_list_of_turns_is_rejected_with_400(bad):
    with pytest.raises(guard.Rejected) as error:
        history.clean_history(bad)
    assert error.value.status == 400


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("How do I spin?", "How do I spin?"),
        ("Standalone question: How do I spin?", "How do I spin?"),
        ('"How do I spin?"\nExtra explanation.', "How do I spin?"),
        ("\n\n  How do I spin?  ", "How do I spin?"),
    ],
)
def test_the_rewrite_is_its_first_line_without_label_or_quotes(text, expected):
    assert history.tidy_rewrite(text, "original", 100) == expected


@pytest.mark.parametrize("text", ["", "   \n", "x" * 101])
def test_an_unusable_rewrite_falls_back_to_the_original_question(text):
    assert history.tidy_rewrite(text, "original", 100) == "original"


def rewrite(past, answer="Standalone question: How do I stop the timer in rclpy?"):
    chat = FakeChatModel(answer=answer)
    followup = history.rewrite(
        "and how do I stop it?",
        past,
        "ROS 2 Jazzy",
        llm=ClientChatModel(client=chat),
        params={"temperature": 0.0},
        prompts=PromptSet(answer_version="v3"),
        max_chars=200,
    )
    return followup, chat


def test_there_is_no_rewrite_without_history():
    followup, chat = rewrite([])
    assert followup is None
    assert not chat.calls


def test_a_follow_up_is_rewritten_with_the_earlier_turns_in_the_prompt():
    followup, chat = rewrite(
        [{"question": "How do I create a timer?", "answer": "Use create_timer."}]
    )
    assert followup.asked == "and how do I stop it?"
    assert followup.standalone == "How do I stop the timer in rclpy?"
    assert followup.turns == 1
    messages, params = chat.calls[0]
    assert "How do I create a timer?" in messages[-1]["content"]
    assert params["temperature"] == 0.0
