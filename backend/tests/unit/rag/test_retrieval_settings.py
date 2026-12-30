"""Retrieval settings used by the experiments: search mode, reranker, filters, threshold."""

import pytest
from fixtures.index import DOCS, make_pipeline

from robodocs.llm import FakeReranker
from robodocs.rag.retrieval.retriever import search_options

QUESTION = "rclpy.spin_once callback"


def retrieve(make_settings, reranker=None, stack="", **rag):
    pipeline = make_pipeline(
        DOCS, make_settings(rag={"min_rerank_score": 0.0, **rag}), reranker=reranker
    )
    return pipeline.retrieve(QUESTION, stack)


@pytest.mark.parametrize("mode", ["hybrid", "dense", "bm25"])
def test_search_mode_of_the_settings_reaches_the_store(make_settings, mode):
    found = retrieve(make_settings, search_mode=mode)
    assert found.options.mode == mode and found.sources


def test_keyword_search_alone_gives_no_vector_ranks(make_settings):
    sources = retrieve(make_settings, search_mode="bm25").sources
    assert all(s.vec_rank is None and s.bm25_rank is not None for s in sources)


def test_vector_search_alone_gives_no_keyword_ranks(make_settings):
    sources = retrieve(make_settings, search_mode="dense").sources
    assert all(s.bm25_rank is None and s.vec_rank is not None for s in sources)


def test_reranker_scores_every_passage_when_it_is_on(make_settings):
    reranker = FakeReranker()
    found = retrieve(make_settings, reranker=reranker)
    assert reranker.calls and all(s.rerank_score is not None for s in found.sources)


def test_reranker_is_not_called_when_it_is_off(make_settings):
    reranker = FakeReranker()
    found = retrieve(make_settings, reranker=reranker, rerank=False)
    assert not reranker.calls and found.sources
    assert all(s.rerank_score is None for s in found.sources) and found.best_rerank is None


def test_passages_under_the_reranker_threshold_are_dropped(make_settings):
    every = retrieve(make_settings).sources
    best = retrieve(make_settings, min_rerank_score=1.0).sources
    assert len(best) < len(every) and all(s.rerank_score == 1.0 for s in best)


def test_stack_filter_limits_the_search_to_the_sources_of_the_stack(make_settings):
    found = retrieve(make_settings, stack="Isaac Lab")
    assert found.stack_filtered and "ros2" not in found.options.sources
    assert all(s.source in found.options.sources for s in found.sources)


def test_without_the_stack_filter_every_source_is_searched(make_settings):
    found = retrieve(make_settings, stack="Isaac Lab", stack_filter=False)
    assert not found.stack_filtered and found.options.sources is None


def test_release_notes_are_left_out_unless_the_question_is_about_versions(make_settings):
    settings = make_settings().rag
    assert search_options("How do I spin a node?", "", {}, settings).exclude_doc_types == (
        "release_notes",
    )
    assert search_options("What changed in Jazzy?", "", {}, settings).exclude_doc_types == ()


def test_top_k_of_the_settings_caps_the_passages(make_settings):
    assert len(retrieve(make_settings, top_k=1).sources) == 1
