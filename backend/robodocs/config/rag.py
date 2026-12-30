"""Settings of retrieval: how many passages, how they are found and filtered."""

from __future__ import annotations

from typing import Literal

from pydantic import (
    Field,
)

from robodocs.config.base import SettingsGroup


class RagSettings(SettingsGroup):
    search_mode: Literal["hybrid", "dense", "bm25"] = "hybrid"
    candidates: int = Field(30, ge=1, le=200)
    rrf_k: int = Field(60, ge=1)
    rerank: bool = True
    rerank_candidates: int = Field(30, ge=1, le=200)
    top_k: int = Field(6, ge=1)
    max_top_k: int = Field(6, ge=1)
    min_rerank_score: float = Field(0.5, ge=0.0, le=1.0)
    context_budget_tokens: int = Field(4000, ge=100)
    dedupe_jaccard: float = Field(0.95, ge=0.0, le=1.0)
    section_expansion: bool = True
    stack_filter: bool = True
    release_filter: bool = True
    answer_prompt: str = Field("v3", pattern=r"^v[0-9]+$")
