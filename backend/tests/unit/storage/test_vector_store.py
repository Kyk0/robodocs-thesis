"""The hybrid Qdrant store on the in-memory Qdrant of qdrant-client, with hand-made vectors."""

import pytest
from pydantic import ValidationError
from qdrant_client import QdrantClient

from robodocs.storage.vector.chunks import (
    Chunk,
    SearchOptions,
    assign_sections,
    page_headings,
    page_id,
    page_url,
    section_id,
)
from robodocs.storage.vector.qdrant import HybridStore, rrf

DIM = 4


def raw(source, file, title, text, doc_type="guide"):
    return {
        "source": source,
        "version": source.upper(),
        "file": file,
        "title": title,
        "url": f"https://docs.example/{source}/{file}.html",
        "doc_type": doc_type,
        "text": text,
    }


POINTS = {
    0: (raw("ros2", "launch", "Launch files", "A launch file starts several nodes."), [1, 0, 0, 0]),
    1: (raw("ros2", "launch", "Launch files", "Use the ros2 launch command."), [0.9, 0.1, 0, 0]),
    2: (raw("ros2", "params", "Parameters", "Parameters are set with a yaml file."), [0, 1, 0, 0]),
    3: (raw("mujoco", "xml", "MJCF model", "A body holds geoms and joints."), [0, 0, 1, 0]),
    4: (
        raw("ros2", "notes", "Jazzy notes", "Launch changed in Jazzy.", "release_notes"),
        [0.8, 0, 0, 0.2],
    ),
    5: (
        raw("ros2", "launch", "Launch files", "Launch arguments are declared first."),
        [0.7, 0, 0, 0.3],
    ),
}


def chunks():
    return dict(zip(POINTS, assign_sections([c for c, _ in POINTS.values()])))


@pytest.fixture
def hybrid():
    store = HybridStore(QdrantClient(":memory:"), alias="test_chunks")
    store.create_version("v1", DIM, {"embed_model": "fake"})
    store.upsert("v1", [(i, c, POINTS[i][1]) for i, c in chunks().items()])
    store.activate("v1")
    return store


def test_chunks_of_one_section_are_numbered_in_order_and_share_a_section_id():
    found = chunks()
    assert [found[i].part for i in (0, 1, 5)] == [0, 1, 2]
    assert found[0].section_id == found[1].section_id
    assert found[0].section_id == section_id("ros2", "ROS2", "launch", "Launch files")
    assert found[2].section_id != found[0].section_id


def test_chunks_of_one_page_get_consecutive_offsets_into_the_page_text():
    found = chunks()
    first, second = found[0], found[1]
    assert first.char_start == 0
    assert second.char_start == first.char_end + 2
    assert second.chunk_index == 1


def test_the_headings_of_a_page_stand_where_their_section_begins():
    titles = ["Nav", "Nav > Set up", "Nav > Set up", "Nav > Use > Goals", "Nav > Limits"]
    found = assign_sections([raw("nav2", "nav", title, "12345") for title in titles])
    assert page_headings(found) == [
        (7, 2, "Set up"),
        (21, 2, "Use"),
        (21, 3, "Goals"),
        (28, 2, "Limits"),
    ]


def test_page_ids_ignore_the_section_anchor():
    assert page_url("https://x/p.html#intro") == "https://x/p.html"
    assert page_id("ros2", "https://x/p.html#a") == page_id("ros2", "https://x/p.html#b")
    assert page_id("ros2", "https://x/p.html") != page_id("mujoco", "https://x/p.html")


def test_a_chunk_payload_with_an_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        Chunk(**raw("a", "b", "c", "d"), section_id="x", part=0, extra="no")


def test_bad_version_names_and_existing_versions_are_refused(hybrid):
    with pytest.raises(ValueError, match="bad index version"):
        hybrid.collection("V 1")
    with pytest.raises(FileExistsError):
        hybrid.create_version("v1", DIM, {})


def test_activating_moves_the_alias_and_keeps_the_old_version(hybrid):
    hybrid.create_version("v2", DIM, {})
    hybrid.activate("v2")
    assert hybrid.active_collection() == "test_chunks_v2"
    assert hybrid.versions() == ["v1", "v2"]
    with pytest.raises(LookupError):
        hybrid.activate("v3")


def test_the_active_version_cannot_be_deleted(hybrid):
    hybrid.create_version("v2", DIM, {})
    with pytest.raises(ValueError, match="active version"):
        hybrid.delete_version("v1")
    hybrid.delete_version("v2")
    assert hybrid.versions() == ["v1"]


def test_rrf_adds_one_over_k_plus_rank_for_each_list():
    first = {1: (1, 0.9), 2: (2, 0.5)}
    second = {2: (1, 0.7), 3: (2, 0.1)}
    scores = rrf([first, second], k=60)
    assert scores[1] == pytest.approx(1 / 61)
    assert scores[2] == pytest.approx(1 / 62 + 1 / 61)
    assert scores[3] == pytest.approx(1 / 62)


def test_hybrid_score_is_the_rrf_of_the_dense_and_keyword_ranks(hybrid):
    hits = hybrid.search("launch file", [1, 0, 0, 0], SearchOptions(title_weight=0, rrf_k=60))
    for hit in hits:
        ranks = (r for r in (hit.dense_rank, hit.bm25_rank) if r is not None)
        assert hit.score == pytest.approx(sum(1 / (60 + r) for r in ranks))
    assert hits[0].id == 0
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_dense_mode_returns_the_vector_order_without_keyword_ranks(hybrid):
    hits = hybrid.search("anything", [0, 1, 0, 0], SearchOptions(mode="dense", limit=2))
    assert [h.id for h in hits] == [2, 1]
    assert all(h.bm25_rank is None for h in hits)


def test_bm25_mode_finds_only_points_that_hold_the_words(hybrid):
    hits = hybrid.search("yaml", [1, 0, 0, 0], SearchOptions(mode="bm25", title_weight=0))
    assert [h.id for h in hits] == [2]
    assert hits[0].dense_rank is None


def test_title_weight_lets_a_title_only_match_through(hybrid):
    without = hybrid.search("model", [0, 0, 0, 1], SearchOptions(mode="bm25", title_weight=0))
    with_title = hybrid.search("model", [0, 0, 0, 1], SearchOptions(mode="bm25", title_weight=2))
    assert without == []
    assert [h.id for h in with_title] == [3]


def test_a_source_filter_reaches_both_search_lists(hybrid):
    hits = hybrid.search("launch", [1, 0, 0, 0], SearchOptions(sources=("mujoco",)))
    assert {h.chunk.source for h in hits} == {"mujoco"}


def test_excluded_doc_types_are_left_out_of_both_search_lists(hybrid):
    options = SearchOptions(exclude_doc_types=("release_notes",))
    hits = hybrid.search("launch changed jazzy", [0.8, 0, 0, 0.2], options)
    assert hits
    assert all(h.chunk.doc_type != "release_notes" for h in hits)


def test_a_blank_query_falls_back_to_the_dense_list_only(hybrid):
    hits = hybrid.search("   ", [0, 1, 0, 0], SearchOptions())
    assert hits[0].id == 2
    assert hits[0].bm25_rank is None
    assert hybrid.search("", [0, 1, 0, 0], SearchOptions(mode="bm25")) == []


def test_equal_scores_are_ordered_by_id_so_repeated_searches_agree(hybrid):
    first = hybrid.search("launch", [0, 0, 1, 0], SearchOptions())
    again = hybrid.search("launch", [0, 0, 1, 0], SearchOptions())
    assert [h.id for h in first] == [h.id for h in again]
    for a, b in zip(first, first[1:]):
        assert (-a.score, a.id) < (-b.score, b.id)


@pytest.mark.parametrize("changes", [{"bm25_b": 1.5}, {"mode": "sparse"}, {"limit": 0}])
def test_search_options_reject_bad_values(changes):
    with pytest.raises(ValidationError):
        SearchOptions(**changes)


def test_neighbours_are_the_other_chunks_of_the_same_section_in_reading_order(hybrid):
    middle = hybrid.get([1])[1]
    assert [i for i, _ in hybrid.neighbours(middle)] == [0, 5]
    assert [i for i, _ in hybrid.neighbours(hybrid.get([0])[0])] == [1]
    assert [i for i, _ in hybrid.neighbours(hybrid.get([0])[0], span=2)] == [1, 5]
    assert hybrid.neighbours(hybrid.get([2])[2]) == []


def test_a_page_is_all_its_chunks_in_reading_order(hybrid):
    page = hybrid.get([0])[0].page_id
    assert [i for i, _ in hybrid.page(page)] == [0, 1, 5]
    assert hybrid.page("0123456789abcdef") == []


def test_known_words_asks_the_index_and_can_be_limited_to_sources(hybrid):
    assert hybrid.known_words(["Launch", "geoms", "rclcpp"], None) == {"launch", "geoms"}
    assert hybrid.known_words(["geoms", "yaml"], ["ros2"]) == {"yaml"}


def test_all_chunks_come_back_by_id(hybrid):
    assert [i for i, _ in hybrid.all_chunks()] == list(POINTS)
