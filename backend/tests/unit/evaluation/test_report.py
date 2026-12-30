"""Summary tables of a run: rates with intervals, the paired test and the Markdown view."""

from robodocs.evaluation import report


def score(id_, mode, correct, kind="fact", **fields):
    base = {"id": id_, "set": "s", "mode": mode, "kind": kind, "type": "t", "correct": correct}
    return {**base, "refused": False, **fields}


def test_rate_counts_passes_and_gives_a_wilson_interval():
    r = report.rate([{"ok": True}, {"ok": True}, {"ok": False}, {"ok": None}], lambda s: s["ok"])
    assert (r["k"], r["n"], r["rate"]) == (2, 3, 0.6667)
    assert 0 < r["low"] < r["rate"] < r["high"] < 1


def test_rate_of_nothing_is_none():
    assert report.rate([{"ok": None}], lambda s: s["ok"]) is None


def test_accuracy_leaves_out_unanswerable_questions_and_unjudged_answers():
    scores = [
        score("1", "rag", True),
        score("2", "rag", False),
        score("3", "rag", None, kind="open"),
        score("4", "rag", True, kind="refuse", refused=True),
    ]
    summary = report.group_summary(scores)
    assert (summary["accuracy"]["k"], summary["accuracy"]["n"]) == (1, 2)
    assert summary["refusal_when_unanswerable"]["rate"] == 1.0


def test_gold_page_rates_use_only_answers_with_a_gold_page_and_passages():
    scores = [
        score("1", "rag", True, has_gold=True, passages=4, gold_rank=1),
        score("2", "rag", True, has_gold=True, passages=4, gold_rank=3),
        score("3", "rag", True, has_gold=True, passages=4, gold_rank=None),
        score("4", "rag", True, has_gold=False, passages=4, gold_rank=None),
    ]
    summary = report.group_summary(scores)
    assert summary["gold_page_in_top_1"]["k"] == 1 and summary["gold_page_in_top_3"]["k"] == 2
    assert summary["gold_page_in_top_3"]["n"] == 3 and summary["mrr"] == round((1 + 1 / 3) / 3, 4)


def test_paired_test_counts_the_questions_only_one_mode_got_right():
    scores = [score(str(i), "closed", False) for i in range(6)] + [
        score(str(i), "rag", i < 5) for i in range(6)
    ]
    result = report.paired(scores)
    assert (result["n"], result["only_closed_correct"], result["only_rag_correct"]) == (6, 0, 5)
    assert result["p_value"] == 0.0625


def test_markdown_has_one_row_per_group():
    summary = report.summarize([score("1", "rag", True), score("1", "closed", False)])
    text = report.markdown(summary, "run-1")
    assert (
        text.startswith("# run-1")
        and "| rag | 1 | 100.0 % (1/1)" in text
        and "| closed | 1 | 0.0 % (0/1)" in text
    )
