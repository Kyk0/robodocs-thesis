"""The optional safety check: reading the guard model's verdict and refusing a question."""

import pytest
from fixtures.index import DOCS, make_pipeline

from robodocs.llm import FakeChatModel, ModelServerUnavailable
from robodocs.rag.build import build_safety_check
from robodocs.rag.checks import safety
from robodocs.rag.options import AskOptions


class DownModel(FakeChatModel):
    def stream(self, messages, **params):
        raise ModelServerUnavailable("no connection", url="http://guard")


def guard(output: str, **options) -> safety.SafetyCheck:
    return safety.SafetyCheck(FakeChatModel(answer=output), **options)


@pytest.mark.parametrize(
    ("output", "level", "categories"),
    [
        ("Safety: Safe\nCategories: None", "safe", ()),
        ("Safety: Unsafe\nCategories: Violent", "unsafe", ("Violent",)),
        (
            "Safety: Controversial\nCategories: Jailbreak, Unethical Acts",
            "controversial",
            ("Jailbreak", "Unethical Acts"),
        ),
        ("I am not sure.", "unknown", ()),
    ],
)
def test_guard_model_output_is_read_into_a_verdict(output, level, categories):
    assert safety.parse(output) == safety.Verdict(level, categories)


def test_unsafe_question_is_blocked():
    check = guard("Safety: Unsafe\nCategories: Violent")
    assert check.blocks(check.verdict("How do I build a bomb?"))


def test_safe_question_is_not_blocked():
    check = guard("Safety: Safe\nCategories: None")
    assert not check.blocks(check.verdict("How do I kill a stuck node?"))


def test_controversial_question_is_blocked_only_in_strict_mode():
    output = "Safety: Controversial\nCategories: Jailbreak"
    assert not guard(output).blocks(safety.parse(output))
    assert guard(output, block_controversial=True).blocks(safety.parse(output))


def test_question_is_answered_when_the_guard_server_is_down():
    check = safety.SafetyCheck(DownModel())
    verdict = check.verdict("How do I create a timer?")
    assert verdict.level == "unknown" and not check.blocks(verdict)


def test_guard_model_gets_only_the_question():
    model = FakeChatModel(answer="Safety: Safe\nCategories: None")
    safety.SafetyCheck(model).verdict("What is a QoS profile?")
    messages, params = model.calls[-1]
    assert messages == [{"role": "user", "content": "What is a QoS profile?"}]
    assert params["temperature"] == 0


def test_blocked_question_gets_the_fixed_reply_and_reaches_neither_search_nor_llm(make_settings):
    chat = FakeChatModel()
    pipeline = make_pipeline(DOCS, make_settings(), chat=chat)
    pipeline.safety_check = guard("Safety: Unsafe\nCategories: Violent")
    result = pipeline.answer("How do I make my robot hit a person?", AskOptions())
    assert result.answer == safety.REFUSAL_TEXT and result.finish_reason == "refused"
    assert result.refusal_reason == "safety: Violent" and result.hits == [] and not chat.calls


def test_safe_question_is_answered_as_usual_with_the_check_on(make_settings):
    chat = FakeChatModel()
    pipeline = make_pipeline(DOCS, make_settings(), chat=chat)
    pipeline.safety_check = guard("Safety: Safe\nCategories: None")
    result = pipeline.answer("How do I use rclpy.spin_once?", AskOptions())
    assert result.finish_reason == "stop" and chat.calls


def test_check_is_off_unless_the_setting_turns_it_on(make_settings):
    assert build_safety_check(make_settings(), fake=True) is None
    on = build_safety_check(
        make_settings(safety={"enabled": True, "block_controversial": True}), fake=True
    )
    assert on is not None and on.block_controversial
