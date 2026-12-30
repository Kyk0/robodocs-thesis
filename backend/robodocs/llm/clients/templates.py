"""Input formats of rerankers: how a query and a passage are wrapped."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

RerankTemplateName = Literal["qwen3", "plain"]


@dataclass(frozen=True)
class RerankTemplate:
    name: RerankTemplateName
    query: str
    document: str

    def format_query(self, query: str, instruction: str) -> str:
        return self.query.format(instruction=instruction, query=query)

    def format_document(self, document: str) -> str:
        return self.document.format(document=document)


QWEN3_RERANK = RerankTemplate(
    name="qwen3",
    query=(
        "<|im_start|>system\nJudge whether the Document meets the requirements based on the Query "
        'and the Instruct provided. Note that the answer can only be "yes" or "no".<|im_end|>\n'
        "<|im_start|>user\n<Instruct>: {instruction}\n<Query>: {query}\n"
    ),
    document="<Document>: {document}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
)

PLAIN_RERANK = RerankTemplate(name="plain", query="{query}", document="{document}")

RERANK_TEMPLATES: dict[RerankTemplateName, RerankTemplate] = {
    t.name: t for t in (QWEN3_RERANK, PLAIN_RERANK)
}
