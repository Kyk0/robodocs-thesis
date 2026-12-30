"""Checks around questions and answers: input cleaning, citations and invented code names."""

import pytest

from robodocs.rag.checks import citations, guard, name_check, verifier
from robodocs.rag.results import Source

HITS = [
    {
        "n": 1,
        "url": "https://docs.ros.org/a.html",
        "title": "Writing a publisher",
        "text": "Call node.create_publisher(String, 'topic', 10) and rclpy.spin(node).",
    },
    {
        "n": 2,
        "url": "https://docs.ros.org/b.html",
        "title": "ArticulationCfg",
        "text": "class ArticulationCfg: init_state ...",
    },
]


def test_control_and_invisible_characters_are_removed_but_newlines_and_tabs_stay():
    question = "How\x00 do I\x1b spin\u200b a node?\u202e\nline 2\tx"
    assert guard.clean_text(question, 100) == "How do I spin a node?\nline 2\tx"


def test_a_question_that_is_empty_after_cleaning_is_rejected_with_400():
    with pytest.raises(guard.Rejected) as error:
        guard.clean_text(" \x00\u200b ", 100)
    assert error.value.status == 400


def test_an_empty_stack_is_allowed_when_asked():
    assert guard.clean_text("", 10, "stack", allow_empty=True) == ""


def test_a_text_over_the_limit_is_rejected_with_413_not_cut():
    assert guard.clean_text("a" * 10, 10) == "a" * 10
    with pytest.raises(guard.Rejected) as error:
        guard.clean_text("a" * 11, 10)
    assert error.value.status == 413
    assert "limit is 10" in str(error.value)


def test_the_length_limit_counts_cleaned_text_so_invisible_padding_does_not_help():
    assert guard.clean_text("a" * 10 + "\u200b" * 50, 10) == "a" * 10


def test_citations_come_in_order_of_first_use_without_repeats():
    assert verifier.citations("Use it [2]. Then spin [1][2]. Also [1, 3].") == [2, 1, 3]


def test_indexing_and_code_blocks_are_not_citations():
    answer = "Take `msgs[0]` and x[1].\n```python\nvalues[2] = 3\n```\nDone [1]."
    assert verifier.citations(answer) == [1]


def test_an_unclosed_code_block_hides_the_rest_from_the_citation_scan():
    assert verifier.citations("See [1].\n```python\nq[4] = 0") == [1]


def test_a_markdown_link_is_not_a_citation():
    assert verifier.citations("See [1](https://x.test) and [2].") == [2]


def test_a_citation_of_an_excerpt_that_was_not_given_is_invalid():
    result = verifier.check("Publish with create_publisher [1], see [5].", HITS)
    assert result["valid_citations"] == [1]
    assert result["invalid_citations"] == [5]
    assert result["cited_urls"] == ["https://docs.ros.org/a.html"]


def test_identifiers_found_in_the_excerpts_are_verified_in_any_case():
    answer = "Use `Create_Publisher` and rclpy.spin with ArticulationCFG [1][2]."
    result = verifier.check(answer, HITS)
    assert result["identifiers"] == ["Create_Publisher", "rclpy.spin", "ArticulationCFG"]
    assert result["not_verified"] == []


def test_an_invented_identifier_is_not_verified_and_the_index_may_know_its_parts():
    answer = "Call rclpy.spin_once or spin_twice [1]."
    assert verifier.check(answer, HITS)["not_verified"] == ["rclpy.spin_once", "spin_twice"]
    index = name_check.known_words(["rclpy and spin_once exist elsewhere"])
    result = verifier.check(answer, HITS, index)
    assert result["not_verified_but_in_index"] == ["rclpy.spin_once"]


def test_placeholder_names_are_listed_apart_from_unverified_ones():
    answer = "Run `ros2 pkg create your_package_name` then add my_node, also made_up_call()."
    result = verifier.check(answer, HITS)
    assert {"your_package_name", "my_node"} <= set(result["placeholders"])
    assert "made_up_call" in result["not_verified"]
    assert not set(result["placeholders"]) & set(result["not_verified"])


def test_urls_in_an_answer_are_not_taken_for_code_names():
    answer = "See https://docs.ros.org/en/jazzy/Tutorials.html for spin_once."
    assert verifier.identifiers(answer) == ["spin_once"]


def test_code_names_in_a_question_are_found_and_plain_words_are_not():
    question = "Does rclpy.spin_once work with ArticulationCfg and rclcpp::Node in a launch file?"
    assert name_check.code_names(question) == ["rclpy.spin_once", "ArticulationCfg", "rclcpp::Node"]
    assert name_check.code_names("How do I install ROS 2 on Ubuntu, i.e. without Docker?") == []


def test_a_dotted_name_with_one_unknown_part_is_unknown():
    known = name_check.known_words(["Call rclpy.spin_once(node)."])
    assert name_check.unknown_names("Is rclpy.spin_twice blocking?", known) == ["rclpy.spin_twice"]
    assert name_check.unknown_names("Is RCLPY.Spin_Once blocking?", known) == []


def source(n):
    return Source(
        id=n,
        n=n,
        source="ros2",
        version="v",
        file="f",
        title="Spin",
        url=f"https://x/{n}",
        doc_type="guide",
        text="Use rclpy.spin_once here.",
        section_id="s",
        part=0,
        page_id="p",
        chunk_index=0,
        char_start=0,
        char_end=5,
        section_path=("Spin",),
        site="ROS 2",
        parts=[n],
        spans=[],
        score=1.0,
    )


def test_cited_numbers_keep_only_excerpts_that_exist():
    assert citations.cited_numbers("A [2], B [9], C [1].", [source(1), source(2)]) == [2, 1]


def test_verify_asks_the_index_for_unknown_name_parts_in_the_stack_sources():
    asked = []

    def known_words(words, sources):
        asked.append((list(words), sources))
        return {"rclpy"}

    result = citations.verify("Use rclpy.nope [1].", [source(1)], ["ros2"], known_words)
    assert asked == [(["nope", "rclpy"], ["ros2"])]
    assert result["not_verified"] == ["rclpy.nope"]
    assert result["valid_citations"] == [1]
