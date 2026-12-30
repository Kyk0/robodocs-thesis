"""Choosing excerpts from ranked chunks: one per section, no near-copies, within the budget."""

from fixtures.index import chunk

from robodocs.rag import prompts
from robodocs.rag.retrieval import context
from robodocs.rag.retrieval.retriever import to_document
from robodocs.storage.vector.chunks import Hit, assign_sections


def documents(*specs, rerank=None):
    chunks = assign_sections([chunk(i, **spec) for i, spec in enumerate(specs, 1)])
    docs = [to_document(Hit(id=i, chunk=c, score=1 / i)) for i, c in enumerate(chunks, 1)]
    for d in docs:
        d.metadata["rerank_score"] = rerank
    return docs


WORDS = ("before", "middle", "after")


def words(text):
    return len(text.split())


def no_neighbours(_chunk):
    return []


def test_select_takes_the_first_k_in_rank_order():
    docs = documents({}, {}, {}, {})
    picked = context.select(docs, 2, jaccard=0.95)
    assert [d.id for d in picked] == ["1", "2"]


def test_select_keeps_one_chunk_per_section():
    docs = documents(
        {"title": "Same", "file": "p", "text": "first words"},
        {"title": "Same", "file": "p", "text": "second words"},
        {"title": "Other", "file": "q", "text": "third words"},
    )
    assert [d.id for d in context.select(docs, 3, jaccard=0.95)] == ["1", "3"]


def test_select_drops_a_near_copy_of_a_kept_chunk_from_another_page():
    text = "the same long paragraph about spinning a node once per call"
    docs = documents({"file": "a", "text": text}, {"file": "b", "text": text}, {"file": "c"})
    assert [d.id for d in context.select(docs, 3, jaccard=0.9)] == ["1", "3"]


def test_select_keeps_language_twins_of_the_same_page():
    text = "the same long paragraph about spinning a node once per call"
    docs = documents({"file": "Tutorial-py", "text": text}, {"file": "Tutorial-cpp", "text": text})
    assert [d.id for d in context.select(docs, 2, jaccard=0.9)] == ["1", "2"]


def test_page_family_removes_language_and_platform_words():
    assert (
        context.page_family("Writing-A-Publisher-Py", context.TWIN_WORDS) == "writing-a-publisher"
    )
    assert context.page_family("Install/Ubuntu", context.TWIN_WORDS) == "install"


def build(docs, budget=None, expand=False, neighbours=no_neighbours):
    return context.build_sources(
        docs, budget=budget, expand=expand, count_tokens=words, neighbours=neighbours
    )


def test_sources_are_numbered_from_one_with_their_scores_and_page_data():
    docs = documents({"text": "alpha beta"}, {"text": "gamma"}, rerank=0.91234567)
    sources, used = build(docs)
    assert [s.n for s in sources] == [1, 2]
    assert [s.id for s in sources] == [1, 2]
    assert sources[0].rerank_score == 0.9123
    assert sources[0].score == 0.9123
    assert used == 3


def test_the_token_budget_stops_adding_sources_but_keeps_at_least_one():
    docs = documents({"text": "one two three"}, {"text": "four five six"})
    assert len(build(docs, budget=5)[0]) == 1
    assert len(build(docs, budget=1)[0]) == 1
    assert len(build(docs, budget=6)[0]) == 2


def test_section_expansion_adds_neighbours_in_reading_order_within_the_budget():
    same = {"title": "Sec", "file": "p"}
    parts = assign_sections([chunk(i, text=f"{w} part", **same) for i, w in enumerate(WORDS, 1)])
    doc = to_document(Hit(id=2, chunk=parts[1], score=1.0))
    doc.metadata["rerank_score"] = None

    def neighbours(_chunk):
        return [(3, parts[2]), (1, parts[0])]

    sources, _ = build([doc], expand=True, neighbours=neighbours)
    assert sources[0].text == "before part\n\nmiddle part\n\nafter part"
    assert sources[0].parts == [1, 2, 3]


def test_section_expansion_skips_a_neighbour_that_does_not_fit_the_budget():
    docs = documents({"title": "Sec", "file": "p", "text": "middle part"})
    big = assign_sections([chunk(2, title="Sec", file="p", text="very " * 50)])[0]
    sources, used = build(docs, budget=10, expand=True, neighbours=lambda _c: [(5, big)])
    assert sources[0].text == "middle part"
    assert used == 2


def test_excerpts_are_numbered_and_joined_with_a_blank_line():
    sources, _ = build(documents({"text": "alpha"}, {"text": "beta"}))
    text = context.format_excerpts(sources, prompts.get("context/excerpt"))
    first, second = text.split("\n\n")
    assert first.startswith("[1] (test version)")
    assert second.startswith("[2] (test version)")
    assert "alpha" in first
    assert "URL: https://docs.example/" in first
