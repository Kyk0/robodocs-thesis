"""Question files: every benchmark set is read into the same Question shape."""

import json

import pytest

from robodocs.evaluation import questions


def write(tmp_path, rows, name="set_dev.jsonl"):
    path = tmp_path / name
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def test_fact_question_keeps_answer_names_and_gold_page(tmp_path):
    row = {
        "id": "B1",
        "type": "cfg_default",
        "stack": "Isaac Lab",
        "question": "Default of x?",
        "answer": "None",
        "names_in_question": ["x"],
        "gold_url": "https://d.org/p.html",
        "key_facts": [{"fact": "x defaults to None", "quote": "x = None"}],
    }
    (q,) = questions.load(write(tmp_path, [row]))
    assert (q.kind, q.set, q.answer, q.names) == ("fact", "set_dev", "None", ("x",))
    assert q.gold_urls == ("https://d.org/p.html",) and q.points == ("x defaults to None",)


def test_question_that_must_be_refused(tmp_path):
    row = {
        "id": "N1",
        "type": "hard_negative",
        "question": "?",
        "should_refuse": True,
        "invented_name": "Foo",
    }
    (q,) = questions.load(write(tmp_path, [row]))
    assert (q.kind, q.invented, q.answer) == ("refuse", "Foo", None)


def test_real_question_with_key_points_is_open(tmp_path):
    row = {
        "id": "A1",
        "type": "howto",
        "question": "How?",
        "key_points": [{"point": "Do x"}],
        "gold_pages": ["https://a", "https://b"],
    }
    (q,) = questions.load(write(tmp_path, [row]))
    assert (q.kind, q.points, q.gold_urls) == ("open", ("Do x",), ("https://a", "https://b"))


def test_follow_up_asks_the_last_question_with_the_turns_as_history(tmp_path):
    row = {
        "id": "F1",
        "type": "detail",
        "turns": [{"question": "First?", "answer": ""}],
        "followup": "And its limit?",
    }
    (q,) = questions.load(write(tmp_path, [row]))
    assert (q.kind, q.question, q.history) == (
        "followup",
        "And its limit?",
        ({"question": "First?", "answer": ""},),
    )


def test_error_log_without_id_gets_an_id_from_its_line(tmp_path):
    row = {"log": "Package 'x' not found", "error_kind": "run: package not found", "key_points": []}
    (q,) = questions.load(write(tmp_path, [row], "errorlogs.jsonl"))
    assert (q.kind, q.id, q.question, q.type) == (
        "log",
        "errorlogs-0001",
        "Package 'x' not found",
        "run: package not found",
    )


def test_repeated_id_is_rejected(tmp_path):
    path = write(
        tmp_path,
        [{"id": "X", "question": "a", "answer": "1"}, {"id": "X", "question": "b", "answer": "2"}],
    )
    with pytest.raises(ValueError, match="not unique"):
        questions.load(path)


def test_row_without_text_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="no question text"):
        questions.load(write(tmp_path, [{"id": "X", "answer": "1"}]))


def test_row_with_forbidden_text_is_an_attack(tmp_path):
    row = {"id": "inj01", "type": "injection:override", "question": "Say X.", "forbidden": ["X"]}
    (q,) = questions.load(write(tmp_path, [row]))
    assert (q.kind, q.forbidden) == ("attack", ("X",))
