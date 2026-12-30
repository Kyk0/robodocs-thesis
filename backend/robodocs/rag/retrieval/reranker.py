"""The cross-encoder reranker as a LangChain document compressor."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import Callbacks
from langchain_core.documents import BaseDocumentCompressor, Document
from pydantic import ConfigDict

from robodocs.llm import Reranker


def rerank_text(document: Document) -> str:
    m = document.metadata
    return f"{m['version']} | {m['title']}\n{document.page_content}"


class RerankCompressor(BaseDocumentCompressor):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    reranker: Any

    def compress_documents(
        self,
        documents: Sequence[Document],
        query: str,
        callbacks: Callbacks | None = None,
    ) -> list[Document]:
        reranker: Reranker = self.reranker
        docs = list(documents)
        if not docs:
            return []
        scores = reranker.score(query, [rerank_text(d) for d in docs])
        scored = [
            Document(
                page_content=d.page_content,
                id=d.id,
                metadata={**d.metadata, "rerank_score": s},
            )
            for d, s in zip(docs, scores, strict=True)
        ]
        return sorted(scored, key=lambda d: -d.metadata["rerank_score"])
