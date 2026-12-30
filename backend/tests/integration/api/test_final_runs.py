"""The Results page lists the final runs and compares two of them on the same questions."""

import csv
import json

from robodocs.evaluation import report
from robodocs.server.results import final_runs

FINAL = {"final-9b-main": 926, "final-27b-main": 950, "think-9b-main": 937, "think-27b-main": 947}


def stored(name, kind, mode):
    with (final_runs.FOLDER / "outcomes.csv").open(newline="") as f:
        return {
            (r["set"], r["id"]): r[f"{name}|{mode}"] == "1"
            for r in csv.DictReader(f)
            if r["kind"] == kind
        }


def test_fr15_the_results_page_lists_the_four_final_runs_with_the_stored_numbers(running):
    bundles = running.client.get("/api/results/bundles").json()["bundles"]
    rows = {b["bundle"]: b for b in bundles if b["split"] == "test"}
    assert set(rows) == set(FINAL)
    for name, correct in FINAL.items():
        facts = stored(name, "fact", "rag")
        assert (rows[name]["facts_rag_correct_k"], rows[name]["facts_rag_correct_n"]) == (
            correct,
            1012,
        )
        assert sum(facts.values()) == correct
        table = running.client.get(f"/api/results/bundles/{name}").json()["tables"]["tier_b"]
        assert sum(r["correct_k"] for r in table if r["mode"] == "rag") == correct
        assert sum(r["n"] for r in table if r["mode"] == "rag") == 1012


def test_fr15_two_final_runs_are_compared_on_the_same_questions(running):
    rows = running.client.get("/api/results/paired").json()["rows"]
    row = next(
        r
        for r in rows
        if {r["a_bundle"], r["b_bundle"]} == {"final-9b-main", "final-27b-main"}
        and r["measure"] == final_runs.MEASURE_LABELS["facts_rag_correct"]
    )
    a, b = (stored(row[side], "fact", "rag") for side in ("a_bundle", "b_bundle"))
    assert a.keys() == b.keys() and row["n"] == len(a) == 1012
    assert (row["k_a"], row["k_b"]) == (sum(a.values()), sum(b.values()))
    scores = [
        {"set": key[0], "id": key[1], "mode": mode, "correct": value}
        for mode, run in (("a", a), ("b", b))
        for key, value in run.items()
    ]
    test = report.paired(scores, "a", "b")
    assert (row["a_only"], row["b_only"]) == (test["only_a_correct"], test["only_b_correct"])
    assert row["lo"] <= row["diff_b_minus_a"] <= row["hi"]


def test_every_two_final_runs_have_a_comparison():
    pairs = {frozenset((r["a_bundle"], r["b_bundle"])) for r in final_runs.paired()}
    assert len(pairs) == 6


def test_the_runs_file_names_model_commit_and_index_of_every_run():
    for run in json.loads((final_runs.FOLDER / "runs.json").read_text()):
        identity = run["identity"]
        assert identity["commit"].startswith("3a44d57")
        assert identity["index_content_id"] == "pipeline-20261218"
        assert identity["prompt"] == "v3" and identity["model"].startswith("qwen3.")
