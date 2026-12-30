"""The evaluation runner: one record per answer, resumable, errors kept as records."""

import json

from robodocs.evaluation import runner
from robodocs.evaluation.__main__ import parse_overrides
from robodocs.evaluation.questions import Question
from robodocs.rag.results import AnswerResult


class StubPipeline:
    def __init__(self):
        self.calls = []

    def answer(self, question, options, *, stack="", history=()):
        self.calls.append((question, options.use_docs, options.debug, stack, tuple(history)))
        if question == "boom":
            raise RuntimeError("model server down")
        return AnswerResult(
            question=question,
            stack=stack,
            rag=options.use_docs,
            thinking=False,
            ms={"first_token": 5},
            answer="answer to " + question,
            usage={"prompt_tokens": 3, "completion_tokens": 2},
            finish_reason="stop",
        )


def q(id_, text, kind="fact", **fields):
    return Question(id=id_, set="s", kind=kind, type="t", question=text, **fields)


def records(folder):
    return [json.loads(line) for line in (folder / runner.ANSWERS).read_text().splitlines()]


def test_every_question_is_answered_in_every_mode(tmp_path):
    pipeline = StubPipeline()
    written = runner.run(
        pipeline, [q("1", "a"), q("2", "b")], tmp_path, ("rag", "closed"), workers=2
    )
    assert written == 4
    assert sorted((r["id"], r["mode"], r["answer"]) for r in records(tmp_path)) == [
        ("1", "closed", "answer to a"),
        ("1", "rag", "answer to a"),
        ("2", "closed", "answer to b"),
        ("2", "rag", "answer to b"),
    ]


def test_stack_history_and_log_mode_reach_the_pipeline(tmp_path):
    pipeline = StubPipeline()
    turns = ({"question": "first", "answer": ""},)
    runner.run(
        pipeline, [q("1", "next", stack="ROS 2 Jazzy", history=turns)], tmp_path, ("rag",), 1
    )
    runner.run(pipeline, [q("2", "Traceback", kind="log")], tmp_path, ("closed",), 1)
    assert pipeline.calls == [
        ("next", True, False, "ROS 2 Jazzy", turns),
        ("Traceback", False, True, "", ()),
    ]


def test_second_run_answers_only_what_is_missing(tmp_path):
    pipeline = StubPipeline()
    runner.run(pipeline, [q("1", "a")], tmp_path, ("rag",), 1)
    written = runner.run(pipeline, [q("1", "a"), q("2", "b")], tmp_path, ("rag",), 1)
    assert written == 1 and len(records(tmp_path)) == 2


def test_failed_answer_is_recorded_and_asked_again_next_time(tmp_path):
    pipeline = StubPipeline()
    runner.run(pipeline, [q("1", "boom")], tmp_path, ("rag",), 1)
    assert records(tmp_path)[0]["error"] == "RuntimeError: model server down"
    assert runner.done_keys(tmp_path) == set()


def test_overrides_are_grouped_by_settings_group():
    assert parse_overrides(["rag.top_k=6", "rag.rerank=false", "safety.enabled=true"]) == {
        "rag": {"top_k": "6", "rerank": "false"},
        "safety": {"enabled": "true"},
    }
