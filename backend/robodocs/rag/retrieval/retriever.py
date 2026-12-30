"""Search: a LangChain retriever over the hybrid Qdrant store."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict

from robodocs.config import RagSettings
from robodocs.llm import Embedder
from robodocs.storage.vector.chunks import Hit, SearchOptions
from robodocs.storage.vector.qdrant import HybridStore

VERSION_QUESTION = re.compile(
    r"\b(version|versions|changed?|changes|migrat\w*|deprecat\w*|upgrad\w*|release\w*|"
    r"difference|differ|since|old|older|previous|ardent|bouncy|crystal|dashing|eloquent|"
    r"foxy|galactic|humble|iron|jazzy|kilted|lyrical|rolling)\b"
)

RELEASE_NOTES = "release_notes"
Catalogue = Mapping[str, Mapping[str, Any]]


def is_version_question(question: str) -> bool:
    return VERSION_QUESTION.search(question.lower()) is not None


def stack_sources(stack: str, sources: Catalogue) -> list[str]:
    label = stack.lower()
    found = [key for key, s in sources.items() if any(w in label for w in s["stack_words"])]
    return found or list(sources)


def search_options(
    question: str, stack: str, sources: Catalogue, settings: RagSettings
) -> SearchOptions:
    exclude_notes = settings.release_filter and not is_version_question(question)
    chosen = stack_sources(stack, sources) if settings.stack_filter else None
    return SearchOptions(
        mode=settings.search_mode,
        candidates=settings.candidates,
        limit=2 * settings.candidates,
        rrf_k=settings.rrf_k,
        sources=tuple(chosen) if chosen else None,
        exclude_doc_types=(RELEASE_NOTES,) if exclude_notes else (),
    )


def to_document(hit: Hit) -> Document:
    return Document(
        page_content=hit.chunk.text,
        id=str(hit.id),
        metadata={
            **hit.chunk.model_dump(),
            "id": hit.id,
            "score": hit.score,
            "dense_rank": hit.dense_rank,
            "dense_score": hit.dense_score,
            "bm25_rank": hit.bm25_rank,
            "bm25_score": hit.bm25_score,
        },
    )


class HybridRetriever(BaseRetriever):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    store: HybridStore
    embedder: Any

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
        options: SearchOptions | None = None,
    ) -> list[Document]:
        embedder: Embedder = self.embedder
        hits = self.store.search(query, embedder.embed_query(query), options or SearchOptions())
        return [to_document(h) for h in hits]
