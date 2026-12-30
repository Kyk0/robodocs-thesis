"""Building an index version: chunking a source, embedding, the manifest and verification."""

import hashlib
import json

import pytest
from fixtures.catalogue import write_catalogue
from fixtures.index import DIM
from qdrant_client import QdrantClient

from robodocs.indexing.build import config, indexer
from robodocs.indexing.build.manifest import (
    BuildManifest,
    Chunking,
    SourceRecord,
    catalogue_digest,
    manifest_path,
    write_manifest,
)
from robodocs.indexing.build.verify import verify
from robodocs.indexing.sources.catalogue import load_catalogue
from robodocs.llm import FakeEmbedder
from robodocs.storage.vector.qdrant import HybridStore

EMBED_MODEL = "fake-embedder"


def page(heading, paragraphs=12):
    body = "\n\n".join(
        f"Paragraph {i} explains {heading.lower()} in some detail." for i in range(paragraphs)
    )
    return f"# {heading}\n\n{body}\n"


def markdown_source(raw, **extra):
    folder = raw / "tool" / "docs"
    folder.mkdir(parents=True)
    (folder / "guide.md").write_text(page("Guide"))
    (folder / "notes.md").write_text(page("Notes"))
    return {
        "kind": "markdown",
        "dir": folder,
        "url": "https://docs.example/{path}",
        "label": "Tool 1.0",
        "skip": [],
        "own_release_notes": [],
        **extra,
    }


@pytest.fixture
def chunk_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW", tmp_path / "raw")
    monkeypatch.setattr(config, "MAX_CHUNK_CHARS", 300)
    return tmp_path / "raw"


def test_chunks_of_a_source_stay_within_the_chunk_size_limit(chunk_limits):
    chunks = indexer.source_chunks("tool", markdown_source(chunk_limits), "abc123")
    assert len(chunks) > 2
    assert max(len(c["text"]) for c in chunks) <= config.MAX_CHUNK_CHARS


def test_chunk_dicts_carry_source_page_url_and_title(chunk_limits):
    chunks = indexer.source_chunks("tool", markdown_source(chunk_limits), "abc123")
    first = chunks[0]
    assert first["source"] == "tool"
    assert first["version"] == "Tool 1.0"
    assert first["file"] == "guide"
    assert first["url"].startswith("https://docs.example/guide/")
    assert first["title"] == "Guide"
    assert first["doc_type"] == "guide"


def test_release_notes_pages_are_tagged_unless_they_are_the_sources_own(chunk_limits):
    source = markdown_source(
        chunk_limits, release_notes=["notes", "guide"], own_release_notes=["guide"]
    )
    kinds = {c["file"]: c["doc_type"] for c in indexer.source_chunks("tool", source, "abc")}
    assert kinds == {"guide": "guide", "notes": "release_notes"}


def test_skipped_pages_are_not_indexed(chunk_limits):
    source = markdown_source(chunk_limits, skip=["notes"])
    assert {c["file"] for c in indexer.source_chunks("tool", source, "abc")} == {"guide"}


def test_a_source_with_only_the_required_catalogue_fields_can_be_chunked(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW", tmp_path / "raw")
    path = write_catalogue(tmp_path, "tool")
    source = load_catalogue(path).legacy(config.RAW)["tool"]
    source.update(kind="markdown")
    source["dir"].mkdir(parents=True)
    (source["dir"] / "guide.md").write_text(page("Guide"))
    assert indexer.source_chunks("tool", source, "abc")


def test_embedding_reuses_vectors_and_embeds_equal_texts_once():
    embedder = FakeEmbedder(DIM)
    chunks = [
        {"version": "v", "title": "t", "text": "same"},
        {"version": "v", "title": "t", "text": "same"},
        {"version": "v", "title": "t", "text": "other"},
    ]
    vectors, embedded = indexer.embed_chunks(embedder, chunks)
    assert embedded == 2
    assert vectors[0] == vectors[1]
    reuse = {indexer.embed_text(c): v for c, v in zip(chunks, vectors)}
    again, embedded_again = indexer.embed_chunks(FakeEmbedder(DIM), chunks, reuse)
    assert embedded_again == 0
    assert again == vectors


def test_embedding_nothing_is_an_error():
    with pytest.raises(ValueError, match="no chunks"):
        indexer.embed_chunks(FakeEmbedder(DIM), [])


def test_a_version_is_never_written_twice():
    store = HybridStore(QdrantClient(":memory:"), alias="twice")
    chunk = {
        "source": "ros2",
        "version": "v",
        "file": "f",
        "title": "t",
        "url": "https://x/f.html",
        "doc_type": "guide",
        "text": "hello",
    }
    vector = FakeEmbedder(DIM).embed_query("hello")
    indexer.write_version(store, "b1", [chunk], [vector], {})
    with pytest.raises(FileExistsError, match="choose another --version"):
        indexer.write_version(store, "b1", [chunk], [vector], {})


def make_manifest(catalogue, version, counts, **changes):
    fields = {
        "version": version,
        "built": "2026-12-01 10:00",
        "seconds": 1,
        "catalogue_sha256": "0" * 64,
        "embed_model": EMBED_MODEL,
        "embed_revision": "rev",
        "dim": DIM,
        "chunking": Chunking.current(),
        "partial": False,
        "chunks": sum(counts.values()),
        "embedded": sum(counts.values()),
        "sources": {k: SourceRecord.of(catalogue[k], "c0ffee", n) for k, n in counts.items()},
    }
    return BuildManifest(**{**fields, **changes})


def build_version(tmp_path, counts=None, **changes):
    catalogue = load_catalogue(write_catalogue(tmp_path, "alpha", "beta"))
    counts = counts or {"alpha": 3, "beta": 2}
    embedder = FakeEmbedder(DIM)
    chunks = [
        {
            "source": key,
            "version": catalogue[key].label,
            "file": f"page{i}",
            "title": f"Heading {key} {i}",
            "url": f"https://docs.example/{key}/page{i}.html",
            "doc_type": "guide",
            "text": f"Text of chunk {i} of {key} about topic {key}{i}.",
        }
        for key, n in counts.items()
        for i in range(n)
    ]
    vectors = embedder.embed_documents([indexer.embed_text(c) for c in chunks])
    store = HybridStore(QdrantClient(":memory:"), alias="built")
    manifest = make_manifest(catalogue, "b1", counts, **changes)
    indexer.write_version(store, "b1", chunks, vectors, manifest.dump())
    return store, catalogue, manifest


def test_a_good_build_passes_verification(tmp_path):
    store, catalogue, _ = build_version(tmp_path)
    assert verify(store, "b1", catalogue, EMBED_MODEL) == []


def test_verification_names_a_different_embedding_model(tmp_path):
    store, catalogue, _ = build_version(tmp_path)
    problems = verify(store, "b1", catalogue, "another-model")
    assert [p for p in problems if "embedding model" in p]


def test_verification_finds_catalogue_sources_missing_from_a_full_build(tmp_path):
    store, catalogue, _ = build_version(tmp_path, counts={"alpha": 3})
    problems = verify(store, "b1", catalogue, EMBED_MODEL)
    assert any("missing from the build" in p and "beta" in p for p in problems)


def test_verification_allows_a_partial_build_of_some_sources(tmp_path):
    store, catalogue, _ = build_version(tmp_path, counts={"alpha": 3}, partial=True)
    assert verify(store, "b1", catalogue, EMBED_MODEL) == []


def test_verification_finds_points_missing_against_the_manifest(tmp_path):
    store, catalogue, _ = build_version(tmp_path)
    store.client.delete("built_b1", points_selector=[0])
    problems = verify(store, "b1", catalogue, EMBED_MODEL)
    assert any("points, manifest says" in p for p in problems)


def test_verification_of_a_version_that_does_not_exist_says_so(tmp_path):
    store, catalogue, _ = build_version(tmp_path)
    assert verify(store, "nope", catalogue, EMBED_MODEL) == ["collection built_nope does not exist"]


def test_manifest_is_written_under_the_data_folder_and_reads_back(tmp_path):
    _, catalogue, manifest = build_version(tmp_path)
    path = write_manifest(tmp_path / "data", manifest)
    assert path == manifest_path(tmp_path / "data", "b1")
    assert BuildManifest.model_validate(json.loads(path.read_text())) == manifest


def test_catalogue_digest_is_the_sha256_of_the_file(tmp_path):
    path = write_catalogue(tmp_path, "alpha")
    assert catalogue_digest(path) == hashlib.sha256(path.read_bytes()).hexdigest()
