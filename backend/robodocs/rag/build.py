"""Build the answer pipeline from the settings: connects to Qdrant and the model servers."""

from __future__ import annotations

from robodocs.config import Settings, get_settings
from robodocs.indexing.sources.catalogue import load_catalogue
from robodocs.llm import (
    ChatModel,
    EndpointSettings,
    FakeChatModel,
    HttpChatModel,
    ModelSettings,
    build_model_clients,
)
from robodocs.rag.checks.safety import SafetyCheck
from robodocs.rag.generation.prompting import PromptSet
from robodocs.rag.pipeline import RagPipeline
from robodocs.rag.retrieval.context import TokenCounter
from robodocs.storage.vector.connect import open_store


def approximate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def hf_token_counter(model: str, revision: str) -> TokenCounter:
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_pretrained(model, revision=revision)
    return lambda text: len(tokenizer.encode(text).ids)


def build_safety_check(settings: Settings, fake: bool) -> SafetyCheck | None:
    safety = settings.safety
    if not safety.enabled:
        return None
    model: ChatModel = (
        FakeChatModel(answer="Safety: Safe\nCategories: None")
        if fake
        else HttpChatModel(
            EndpointSettings(
                base_url=safety.url,
                served_name=safety.name,
                read_timeout_s=safety.timeout_s,
                deadline_s=safety.timeout_s,
                retries=0,
            )
        )
    )
    return SafetyCheck(model, safety.block_controversial)


def build_pipeline(
    settings: Settings | None = None, model_settings: ModelSettings | None = None
) -> RagPipeline:
    settings = settings or get_settings()
    model_settings = model_settings or ModelSettings.from_env()
    prompts = PromptSet(answer_version=settings.rag.answer_prompt)
    models = build_model_clients(
        model_settings,
        query_instruction=prompts.query_instruction,
        rerank_instruction=prompts.rerank_instruction,
    )
    count_tokens = (
        approximate_tokens
        if model_settings.backend == "fake"
        else hf_token_counter(settings.models.embed_model, settings.models.embed_revision)
    )
    return RagPipeline(
        open_store(settings),
        models,
        settings,
        sources=load_catalogue().legacy(settings.paths.raw),
        count_tokens=count_tokens,
        prompts=prompts,
        safety_check=build_safety_check(settings, model_settings.backend == "fake"),
    )
