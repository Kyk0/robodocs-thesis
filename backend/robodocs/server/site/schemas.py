"""Replies of health, settings, index statistics, examples, chunks and metrics."""

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import Field

from robodocs.server.common.schemas import OpenReply, Reply


class Health(Reply):
    status: Literal["ok", "down"]
    index: bool
    llm: bool
    chunks: int
    auth_mode: Literal["accounts", "code"]
    signup: bool


class GenerationDefaults(Reply):
    model: str
    temperature: float
    max_tokens: int
    thinking: bool


class Ranges(Reply):
    temperature: tuple[float, float]
    max_tokens: tuple[int, int]
    top_k: tuple[int, int]


class Limits(Reply):
    question_chars: int
    log_chars: int
    comment_chars: int


class RagDefaults(Reply):
    rag: bool
    top_k: int


class ThinkingDefaults(Reply):
    temperature: float
    max_tokens: int


class ModelList(Reply):
    default: str
    running: list[str]


class Settings(Reply):
    rag_defaults: RagDefaults
    generation_defaults: GenerationDefaults
    ranges: Ranges
    limits: Limits
    stacks: list[str]
    thinking_defaults: ThinkingDefaults
    models: ModelList


class SourceStats(OpenReply):
    chunks: int
    files: int


class Stats(OpenReply):
    version: str
    content_id: str | None = None
    commit: str
    chunks: int
    avg_chars: int
    max_chars: int
    over_limit: int
    llm: str
    top_k: int
    thinking: bool
    sources: dict[str, SourceStats]
    doc_types: dict[str, int]
    steps: dict[str, dict[str, Any]]
    default_retrieval: dict[str, Any]
    stack_choices: dict[str, list[str] | str]
    stack_tools: dict[str, list[str]]
    extra_stacks: list[str]


class Example(Reply):
    id: str
    question: str
    stack: str


class ExampleGroup(Reply):
    tool: str
    examples: list[Example]


class Examples(Reply):
    source: str
    groups: list[ExampleGroup]


class Chunk(Reply):
    id: int
    source: str
    version: str
    file: str
    title: str
    url: str
    doc_type: str
    text: str


class ChunkPage(Reply):
    total: int
    items: list[Chunk]


class StackHint(Reply):
    stack: str | None


class MetricsWindow(StrEnum):
    hour = "1h"
    day = "24h"
    week = "7d"


class OpsMetrics(OpenReply):
    window: MetricsWindow
    from_: datetime = Field(alias="from")
    to: datetime
    log_from: dict[str, datetime | None]
    requests: dict[str, Any]
