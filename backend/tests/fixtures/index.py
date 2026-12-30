"""A small in-memory index and an answer pipeline over it, with fake models."""

from pathlib import Path

import pytest
from qdrant_client import QdrantClient

from robodocs.config import Settings
from robodocs.indexing.sources.catalogue import load_catalogue
from robodocs.llm import FakeChatModel, FakeEmbedder, FakeReranker, ModelClients
from robodocs.rag.build import approximate_tokens
from robodocs.rag.generation.prompting import PromptSet
from robodocs.rag.pipeline import RagPipeline
from robodocs.storage.vector.chunks import assign_sections
from robodocs.storage.vector.qdrant import HybridStore

DIM = 64


def chunk(cid, source="ros2", file=None, title=None, text=None, doc_type="guide", **extra):
    return {
        "source": source,
        "version": "test version",
        "file": file or f"page-{cid}",
        "title": title or f"Section {cid}",
        "text": text or f"Unique text of chunk {cid}.",
        "url": f"https://docs.example/{source}/page-{cid}.html",
        "doc_type": doc_type,
        **extra,
    }


DOCS = {
    1: chunk(1, text="Use rclpy.spin_once to process one callback.", title="Executors"),
    2: chunk(2, source="ros2-humble", text="Use rclpy.spin_once in Humble to run a callback."),
    3: chunk(
        3,
        source="isaaclab",
        text="Create the environment with gym.make and the Isaac task name.",
    ),
    4: chunk(4, text="Jazzy changed the callback behaviour.", doc_type="release_notes"),
}


def make_store(docs, embedder=None, alias="test_chunks") -> HybridStore:
    embedder = embedder or FakeEmbedder(DIM)
    store = HybridStore(QdrantClient(":memory:"), alias=alias)
    store.create_version("v1", embedder.dimensions, {"built": "test"})
    ids = sorted(docs)
    chunks = assign_sections([docs[i] for i in ids])
    vectors = embedder.embed_documents([c.text for c in chunks])
    store.upsert("v1", list(zip(ids, chunks, vectors)))
    store.activate("v1")
    return store


def make_pipeline(docs, settings: Settings, chat=None, reranker=None) -> RagPipeline:
    embedder = FakeEmbedder(DIM)
    models = ModelClients(
        embedder=embedder, reranker=reranker or FakeReranker(), chat=chat or FakeChatModel()
    )
    return RagPipeline(
        make_store(docs, embedder),
        models,
        settings,
        sources=load_catalogue().legacy(Path("/unused-raw")),
        count_tokens=approximate_tokens,
        prompts=PromptSet(answer_version=settings.rag.answer_prompt),
    )


@pytest.fixture
def store():
    store = make_store(DOCS)
    yield store
    store.client.close()
