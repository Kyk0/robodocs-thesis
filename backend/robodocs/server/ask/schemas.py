"""Requests and replies of questions and answers."""

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import Field, RootModel, StrictBool, StrictFloat, StrictInt

from robodocs.server.common.schemas import ErrorCode, Reply, Schema

STACK_CHARS = 200
COMMENT_CHARS = 500
HISTORY_TURNS = 10
HISTORY_CHARS = 20000


class Rating(StrEnum):
    useful = "useful"
    not_useful = "not_useful"


class RagOptions(Schema):
    rag: StrictBool | None = None
    top_k: StrictInt | None = Field(None, ge=1)


class GenerationOptions(Schema):
    model: str | None = None
    temperature: StrictFloat | None = Field(None, ge=0)
    max_tokens: StrictInt | None = Field(None, ge=1)
    thinking: StrictBool | None = None


class HistoryTurn(Schema):
    question: str = Field(min_length=1, max_length=HISTORY_CHARS)
    answer: str = Field("", max_length=HISTORY_CHARS)


class RetrieveRequest(Schema):
    question: str = Field(min_length=1)
    stack: str = Field("", max_length=STACK_CHARS)
    rag: RagOptions = RagOptions()


class AskRequest(RetrieveRequest):
    question: str = Field(min_length=1)
    generation: GenerationOptions = GenerationOptions()
    history: list[HistoryTurn] = Field([], max_length=HISTORY_TURNS)
    debug: StrictBool = False
    chat_id: StrictInt | None = Field(None, ge=1)


class Hit(Reply):
    n: int
    id: int
    parts: list[int]
    source: str
    version: str
    file: str
    title: str
    url: str
    source_url: str | None = None
    doc_type: str
    text: str
    score: float
    vec_rank: int | None = None
    vec_score: float | None = None
    bm25_rank: int | None = None
    bm25_score: float | None = None
    rrf: float | None = None
    rerank_score: float | None = None


class RetrievalInfo(Reply):
    top_k: int | None = None
    stack_sources: list[str] | None = None
    release_notes_excluded: bool | None = None
    relevant: int | None = None
    best_rerank: float | None = None
    source_tokens: int = 0
    search_ms: int | None = None
    rerank_ms: int | None = None
    prompt: str | None = None


class RetrieveResponse(Reply):
    hits: list[Hit]
    retrieval: RetrievalInfo


class Usage(Reply):
    prompt_tokens: int = 0
    completion_tokens: int = 0


class StageTimings(Reply):
    rewrite: int = 0
    retrieve: int = 0
    rerank: int = 0
    llm: int = 0
    first_token: int = 0
    total: int = 0


class Followup(Reply):
    asked: str
    standalone: str
    turns: int
    usage: Usage


class Verification(Reply):
    citations: list[int]
    valid_citations: list[int]
    invalid_citations: list[int]
    cited_urls: list[str]
    identifiers: list[str]
    not_verified: list[str]
    placeholders: list[str]


class Span(Reply):
    chunk_id: str
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    cited: bool
    citation: int | None = None


class SourcePage(Reply):
    page_id: str
    title: str
    site: str
    section_path: list[str]
    url: str
    role: Literal["cited", "also_relevant", "considered"]
    score: float
    why: str | None = None
    version: str | None = None
    stack: str | None = None
    spans: list[Span]


class PageHeading(Reply):
    start: int
    level: int
    text: str


class PageText(Reply):
    page_id: str
    title: str
    url: str
    section_path: list[str]
    text: str
    headings: list[PageHeading] = []


class PromptMessage(Reply):
    role: Literal["system", "user", "assistant"]
    content: str


class SourcesPart(Reply):
    question: str
    stack: str
    rag: bool
    thinking: bool
    hits: list[Hit]
    retrieval: RetrievalInfo | None
    followup: Followup | None
    messages: list[PromptMessage]
    debug: dict[str, Any] | None = None
    ms: StageTimings
    chat_id: int | None = None
    pages: list[SourcePage] = []


class AnswerResponse(SourcesPart):
    answer: str
    answer_html: str
    answer_id: str
    finish_reason: str | None
    usage: Usage
    verify: Verification | None
    reasoning_chars: int = 0
    refusal_reason: str | None = None


class CompareResponse(Reply):
    rag: AnswerResponse
    no_rag: AnswerResponse


class SourcesEvent(SourcesPart):
    event: Literal["sources"] = "sources"


class TokenEvent(Reply):
    event: Literal["token"] = "token"
    text: str


class DoneEvent(AnswerResponse):
    event: Literal["done"] = "done"


class ErrorEvent(Reply):
    event: Literal["error"] = "error"
    error: str
    code: ErrorCode | None = None
    kind: str


class StreamEvent(
    RootModel[
        Annotated[SourcesEvent | TokenEvent | DoneEvent | ErrorEvent, Field(discriminator="event")]
    ]
):
    pass


class RatingRequest(Schema):
    rating: Rating
    comment: str = Field("", max_length=COMMENT_CHARS)


class RatingResponse(Reply):
    ok: bool = True
    answer_id: str
    rating: Rating
