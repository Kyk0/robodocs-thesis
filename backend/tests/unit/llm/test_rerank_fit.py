"""Shorter versions of a query and a passage for a reranker with a short context."""

from robodocs.llm.clients.rerank_fit import MIN_CHARS, is_length_error, shorter_pairs


def test_pairs_that_already_fit_the_budget_give_no_shorter_version():
    assert list(shorter_pairs("query", "passage", 1000)) == []


def test_every_version_is_shorter_than_the_one_before_and_than_the_input():
    query, document = "q" * 300, "d" * 5000
    sizes = [len(q) + len(d) for q, d in shorter_pairs(query, document, 2000)]
    assert sizes == sorted(sizes, reverse=True)
    assert sizes[0] <= 2000
    assert sizes[-1] >= 1
    assert len(set(sizes)) == len(sizes)


def test_the_query_keeps_a_third_of_the_budget_and_the_start_of_both_texts():
    first = next(iter(shorter_pairs("Q" * 900, "D" * 900, 600)))
    assert first == ("Q" * 200, "D" * 400)


def test_a_short_query_stays_whole_and_the_passage_gets_the_rest():
    assert next(iter(shorter_pairs("short", "D" * 900, 600))) == ("short", "D" * 595)


def test_cutting_stops_below_the_smallest_budget():
    assert all(len(q) + len(d) >= MIN_CHARS // 2 for q, d in shorter_pairs("q", "d" * 10_000, 4096))


def test_length_errors_are_told_from_other_errors():
    assert is_length_error("This model's maximum context length is 2048 tokens")
    assert is_length_error("input is too long")
    assert not is_length_error("unknown field 'top_m'")
