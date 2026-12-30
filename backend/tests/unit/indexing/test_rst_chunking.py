"""Splitting reStructuredText pages into sections and chunks."""

import pytest

from robodocs.indexing.parsers import rst


def chunks(text, max_chars=200, hard_max=1000, min_chars=1, overlap=0):
    return rst.chunk_file(text, max_chars, hard_max, min_chars, overlap)


def test_headings_form_a_path_from_the_page_title_down():
    text = (
        "Title\n=====\n\nIntro.\n\n.. _anchor:\n\nChild\n-----\n\nDetails.\n\n"
        "Sibling\n-------\n\nMore."
    )
    assert [(c["headings"], c["text"]) for c in chunks(text)] == [
        (["Title"], "Intro."),
        (["Title", "Child"], "Details."),
        (["Title", "Sibling"], "More."),
    ]


def test_heading_level_follows_the_order_the_styles_first_appear():
    text = "Aaa\n===\n\nOne.\n\nBbb\n---\n\nTwo.\n\nCcc\n===\n\nThree.\n\nDdd\n---\n\nFour."
    paths = [c["headings"] for c in chunks(text)]
    assert paths == [["Aaa"], ["Aaa", "Bbb"], ["Ccc"], ["Ccc", "Ddd"]]


def test_overline_and_underline_headings_are_both_recognised():
    text = "=====\nTitle\n=====\n\nIntro text.\n\nPart\n----\n\nBody text."
    assert [c["headings"] for c in chunks(text)] == [["Title"], ["Title", "Part"]]


@pytest.mark.parametrize("directive", [".. code-block:: python", ".. code:: python", "Example::"])
def test_code_with_blank_lines_and_heading_like_text_stays_whole(directive):
    code = (
        f"{directive}\n\n    def publish():\n        text = 'heading'\n\n"
        "        # Not a section\n        # -------------\n        return text"
    )
    text = "Publisher\n=========\n\nIntroduction.\n\n" + code + "\n\nNext paragraph."
    found = chunks(text, max_chars=45)
    assert sum(code in c["text"] for c in found) == 1
    assert all(c["headings"] == ["Publisher"] for c in found)


def test_code_over_the_hard_limit_is_not_cut():
    body = "\n".join(f"    publish(message_{i})" for i in range(50))
    code = ".. code-block:: python\n\n" + body
    found = chunks(code, max_chars=100, hard_max=200)
    assert sum(code in c["text"] for c in found) == 1


def test_prose_over_the_hard_limit_is_cut_at_line_breaks_without_losing_lines():
    block = "\n".join(f"plain words {i}" for i in range(50))
    parts = rst.pack([block], max_chars=100, hard_max=200)
    assert len(parts) > 1
    assert all(len(p) <= 200 for p in parts)
    assert "\n".join(parts) == block


def test_chunks_stay_within_the_size_limit_when_blocks_are_small():
    blocks = [f"Paragraph number {i} with some words." for i in range(30)]
    parts = rst.pack(blocks, max_chars=120, hard_max=1000)
    assert len(parts) > 1
    assert all(len(p) <= 120 for p in parts)


def test_overlap_repeats_the_last_block_in_the_next_chunk():
    blocks = [f"paragraph {i} " + "x" * 30 for i in range(6)]
    over = rst.pack(blocks, max_chars=100, hard_max=1000, overlap=1)
    for before, after in zip(over, over[1:]):
        assert after.startswith(before.split("\n\n")[-1])


def test_overlap_is_skipped_when_the_repeated_block_would_fill_half_a_chunk():
    blocks = ["a" * 60, "b" * 60, "c" * 60]
    assert rst.pack(blocks, 100, 1000, overlap=1) == rst.pack(blocks, 100, 1000)


def test_empty_page_and_sections_shorter_than_the_minimum_give_no_chunks():
    assert chunks("") == []
    assert chunks("short", min_chars=10) == []


def test_slug_starts_with_a_letter_like_docutils():
    assert rst.slug("1 Create a package") == "create-a-package"
    assert rst.slug("Writing a publisher (Python)") == "writing-a-publisher-python"


def test_grid_table_rows_become_sentences_with_column_names():
    table = (
        "+-------+---------+\n| Name  | Default |\n+=======+=========+\n"
        "| depth | 3       |\n+-------+---------+"
    )
    text = rst.tables_to_sentences(table)
    assert "Name depth: Default: 3." in text
