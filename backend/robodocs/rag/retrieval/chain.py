"""The retrieval chain: search, rerank, screen the passages and build the context."""

from __future__ import annotations

import dataclasses
import time
from dataclasses import dataclass, field
from typing import Any

from langchain_core.documents import Document
from langchain_core.runnables import Runnable, RunnableLambda

from robodocs.config import RagSettings
from robodocs.llm import ModelClients
from robodocs.rag.checks import passage_rules
from robodocs.rag.results import Source
from robodocs.rag.retrieval import context
from robodocs.rag.retrieval.reranker import RerankCompressor
from robodocs.rag.retrieval.retriever import Catalogue, HybridRetriever, search_options
from robodocs.storage.vector.chunks import Chunk, SearchOptions
from robodocs.storage.vector.qdrant import HybridStore


def elapsed_ms(start: float, end: float | None = None) -> int:
    return round(((end if end is not None else time.time()) - start) * 1000)


@dataclass
class Retrieval:
    question: str
    stack: str
    top_k: int
    options: SearchOptions | None = None
    candidates: list[Document] = field(default_factory=list)
    best_rerank: float | None = None
    screened: int = 0
    sources: list[Source] = field(default_factory=list)
    source_tokens: int = 0
    search_ms: int = 0
    rerank_ms: int = 0

    @property
    def stack_filtered(self) -> bool:
        return bool(self.options and self.options.sources)

    def info(self, prompt_version: str) -> dict[str, Any]:
        options = self.options
        return {
            "top_k": self.top_k,
            "stack_sources": list(options.sources) if options and options.sources else None,
            "release_notes_excluded": bool(options and options.exclude_doc_types),
            "relevant": len(self.candidates),
            "screened": self.screened,
            "best_rerank": None if self.best_rerank is None else round(self.best_rerank, 4),
            "source_tokens": self.source_tokens,
            "search_ms": self.search_ms,
            "rerank_ms": self.rerank_ms,
            "prompt": prompt_version,
        }


class RetrievalChain:
    def __init__(
        self,
        store: HybridStore,
        models: ModelClients,
        settings: RagSettings,
        sources: Catalogue,
        count_tokens: context.TokenCounter,
        screen_passages: bool = False,
    ) -> None:
        self.store = store
        self.settings = settings
        self.sources = sources
        self.count_tokens = count_tokens
        self.screen_passages = screen_passages
        self.retriever = HybridRetriever(store=store, embedder=models.embedder)
        self.reranker = RerankCompressor(reranker=models.reranker)
        self.chain: Runnable[Retrieval, Retrieval] = (
            RunnableLambda(self.search, name="search")
            | RunnableLambda(self.rerank, name="rerank")
            | RunnableLambda(self.screen, name="screen")
            | RunnableLambda(self.build_context, name="context")
        )

    def run(self, question: str, stack: str = "", top_k: int | None = None) -> Retrieval:
        start = Retrieval(question=question, stack=stack, top_k=top_k or self.settings.top_k)
        return self.chain.invoke(start)

    def search(self, r: Retrieval) -> Retrieval:
        t = time.time()
        options = search_options(r.question, r.stack, self.sources, self.settings)
        docs = self.retriever.invoke(r.question, options=options)
        return dataclasses.replace(r, options=options, candidates=docs, search_ms=elapsed_ms(t))

    def rerank(self, r: Retrieval) -> Retrieval:
        if not self.settings.rerank:
            return r
        t = time.time()
        top = r.candidates[: self.settings.rerank_candidates]
        ranked = self.reranker.compress_documents(top, r.question)
        best = ranked[0].metadata["rerank_score"] if ranked else None
        relevant = [
            d for d in ranked if d.metadata["rerank_score"] >= self.settings.min_rerank_score
        ]
        return dataclasses.replace(
            r, candidates=relevant, best_rerank=best, rerank_ms=elapsed_ms(t)
        )

    def screen(self, r: Retrieval) -> Retrieval:
        if not self.screen_passages:
            return r
        clean = [d for d in r.candidates if not passage_rules.check(d.page_content).flagged]
        return dataclasses.replace(r, candidates=clean, screened=len(r.candidates) - len(clean))

    def neighbours(self, chunk: Chunk, span: int = 1) -> list[tuple[int, Chunk]]:
        found = self.store.neighbours(chunk, span)
        if not self.screen_passages:
            return found
        return [(i, c) for i, c in found if not passage_rules.check(c.text).flagged]

    def build_context(self, r: Retrieval) -> Retrieval:
        picked = context.select(r.candidates, r.top_k, jaccard=self.settings.dedupe_jaccard)
        sources, used = context.build_sources(
            picked,
            budget=self.settings.context_budget_tokens,
            expand=self.settings.section_expansion,
            count_tokens=self.count_tokens,
            neighbours=self.neighbours,
        )
        return dataclasses.replace(r, sources=sources, source_tokens=used)
