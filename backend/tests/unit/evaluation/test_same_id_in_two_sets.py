"""Two question sets may use the same id (B2C-0001 is in the colcon and the Cyclone DDS set)."""

import argparse
import csv
import json

import pytest

from robodocs.config import Settings
from robodocs.evaluation import __main__ as cli
from robodocs.evaluation import report, runner

SETS = {"colcon_test": "./colcon.meta", "cyclone_test": "false"}


@pytest.fixture
def run_folder(tmp_path, monkeypatch):
    folder = tmp_path / "results" / "demo"
    folder.mkdir(parents=True)
    files = []
    for name, value in SETS.items():
        path = tmp_path / f"{name}.jsonl"
        row = {"id": "B2C-0001", "type": "option_default", "question": f"{name}?", "answer": value}
        path.write_text(json.dumps(row) + "\n")
        files.append(str(path))
    (folder / "manifest.json").write_text(json.dumps({"questions": dict.fromkeys(files, {})}))
    answers = [
        {"id": "B2C-0001", "set": name, "mode": mode, "answer": f"The default is `{value}`."}
        for name, value in SETS.items()
        for mode in ("rag", "closed")
    ]
    (folder / "answers.jsonl").write_text("".join(json.dumps(a) + "\n" for a in answers))
    monkeypatch.setattr(type(Settings.load().paths), "root", tmp_path)
    return folder


def test_score_keeps_both_answers_and_checks_each_against_its_own_question(run_folder):
    cli.score(argparse.Namespace(name="demo"))
    scores = cli.read_jsonl(run_folder / "scores.jsonl")
    assert {(s["set"], s["mode"]) for s in scores} == {
        (n, m) for n in SETS for m in ("rag", "closed")
    }
    assert all(s["correct"] for s in scores)


def test_score_still_takes_the_latest_answer_of_a_question(run_folder):
    retry = {"id": "B2C-0001", "set": "colcon_test", "mode": "rag", "answer": "It is `other`."}
    with (run_folder / "answers.jsonl").open("a") as out:
        out.write(json.dumps(retry) + "\n")
    cli.score(argparse.Namespace(name="demo"))
    scores = cli.read_jsonl(run_folder / "scores.jsonl")
    assert len(scores) == 4
    assert [(s["set"], s["mode"]) for s in scores if not s["correct"]] == [("colcon_test", "rag")]


def test_audit_shows_each_answer_with_its_own_question(run_folder):
    cli.score(argparse.Namespace(name="demo"))
    cli.audit(argparse.Namespace(name="demo", n=50, seed=0))
    with (run_folder / "audit.csv").open(newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 4
    for row in rows:
        assert row["expected"] == SETS[row["question"].rstrip("?")]
        assert row["expected"] in row["answer"]


def test_paired_counts_the_same_id_of_two_sets_as_two_questions():
    scores = [
        {"id": "B2C-0001", "set": "colcon_test", "mode": "rag", "correct": True},
        {"id": "B2C-0001", "set": "colcon_test", "mode": "closed", "correct": False},
        {"id": "B2C-0001", "set": "cyclone_test", "mode": "rag", "correct": True},
        {"id": "B2C-0001", "set": "cyclone_test", "mode": "closed", "correct": True},
    ]
    result = report.paired(scores)
    assert (result["n"], result["only_rag_correct"], result["only_closed_correct"]) == (2, 1, 0)


def test_a_resumed_run_still_asks_the_question_of_the_other_set(run_folder):
    lines = (run_folder / "answers.jsonl").read_text().splitlines()
    (run_folder / "answers.jsonl").write_text(lines[0] + "\n")
    assert runner.done_keys(run_folder) == {("colcon_test", "B2C-0001", "rag")}
