"""What the pipeline returns: sources, the answer and the stream events."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class PartSpan(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    start: int
    end: int


class Source(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    n: int
    source: str
    version: str
    file: str
    title: str
    url: str
    source_url: str | None = None
    doc_type: str
    text: str
    section_id: str
    part: int
    page_id: str
    chunk_index: int
    char_start: int
    char_end: int
    section_path: tuple[str, ...]
    site: str
    anchor: str = ""
    parts: list[int]
    spans: list[PartSpan]
    score: float
    vec_rank: int | None = None
    vec_score: float | None = None
    bm25_rank: int | None = None
    bm25_score: float | None = None
    rrf: float | None = None
    rerank_score: float | None = None


class FollowUp(BaseModel):
    asked: str
    standalone: str
    turns: int
    usage: dict[str, Any]


Role = Literal["cited", "also_relevant", "considered"]


class Span(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_id: str
    start: int
    end: int
    cited: bool
    citation: int | None = None


class SourcePage(BaseModel):
    model_config = ConfigDict(frozen=True)

    page_id: str
    title: str
    site: str
    version: str | None
    stack: str | None
    section_path: list[str]
    url: str
    role: Role
    score: float
    why: str | None
    spans: list[Span]


class _Answer(BaseModel):
    question: str
    followup: FollowUp | None = None
    debug: dict[str, Any] | None = None
    stack: str
    rag: bool
    hits: list[Source] = []
    pages: list[SourcePage] = []
    retrieval: dict[str, Any] = {}
    messages: list[dict[str, str]] = []
    thinking: bool
    ms: dict[str, int]


class SourcesEvent(_Answer):
    event: Literal["sources"] = "sources"


class TokenEvent(BaseModel):
    event: Literal["token"] = "token"
    text: str


class AnswerResult(_Answer):
    event: Literal["done"] = "done"
    answer: str
    usage: dict[str, Any]
    verify: dict[str, Any] | None = None
    finish_reason: str | None
    reasoning_chars: int = 0
    refusal_reason: str | None = None
    safety_notes: list[str] = []


StreamEvent = SourcesEvent | TokenEvent | AnswerResult
