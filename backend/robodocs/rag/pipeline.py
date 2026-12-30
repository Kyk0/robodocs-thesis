"""The answer pipeline: puts small talk, rewrite, retrieval, answer and check in order."""

from __future__ import annotations

import time
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from robodocs.config import Settings
from robodocs.llm import ModelClients
from robodocs.llm.langchain_chat import to_openai
from robodocs.rag import pages
from robodocs.rag.checks import citations, injection_rules, output_guard, safety
from robodocs.rag.generation import debuglog, history, small_talk
from robodocs.rag.generation.llm_call import ChatModels, generation_params
from robodocs.rag.generation.prompting import PromptSet
from robodocs.rag.options import AskOptions
from robodocs.rag.results import AnswerResult, SourcesEvent, StreamEvent, TokenEvent
from robodocs.rag.retrieval import context
from robodocs.rag.retrieval.chain import Retrieval, RetrievalChain, elapsed_ms
from robodocs.rag.retrieval.retriever import Catalogue, stack_sources
from robodocs.storage.vector.chunks import PAGE_JOIN, page_headings, page_url
from robodocs.storage.vector.qdrant import HybridStore


class RagPipeline:
    def __init__(
        self,
        store: HybridStore,
        models: ModelClients,
        settings: Settings,
        *,
        sources: Catalogue,
        count_tokens: context.TokenCounter,
        prompts: PromptSet | None = None,
        safety_check: safety.SafetyCheck | None = None,
    ) -> None:
        self.store = store
        self.models = models
        self.sources = sources
        self.generation = settings.generation
        self.max_question_chars = settings.limits.max_question_chars
        self.prompts = prompts or PromptSet()
        self.safety_check = safety_check
        self.rules = settings.safety.rules
        self.output_check = settings.safety.output_check
        self.retrieval = RetrievalChain(
            store, models, settings.rag, sources, count_tokens, settings.safety.passage_rules
        )
        self.chats = ChatModels(models.chat, settings.generation.thinking_timeout_s)

    def default_top_k(self) -> int:
        return self.retrieval.settings.top_k

    def retrieve(self, question: str, stack: str = "", top_k: int | None = None) -> Retrieval:
        return self.retrieval.run(question, stack, top_k)

    def answer(self, question: str, options: AskOptions, **kwargs: Any) -> AnswerResult:
        result = None
        for event in self.stream(question, options, **kwargs):
            result = event
        assert isinstance(result, AnswerResult)
        return result

    def stream(
        self,
        question: str,
        options: AskOptions,
        *,
        stack: str = "",
        history: Sequence[Mapping[str, str]] = (),
    ) -> Iterator[StreamEvent]:
        if not options.debug and small_talk.is_small_talk(question):
            yield from small_talk.reply(question, stack, options.use_docs)
            return
        if self.rules:
            matched = injection_rules.check(question)
            if matched.flagged:
                yield from safety.refuse(question, stack, options.use_docs, matched.reason())
                return
        if self.safety_check:
            verdict = self.safety_check.verdict(question)
            if self.safety_check.blocks(verdict):
                yield from safety.refusal(question, stack, options.use_docs, verdict)
                return
        t0 = time.time()
        followup = None if options.debug else self._rewrite(question, history, stack, options)
        standalone = followup.standalone if followup else question
        search = debuglog.search_query(question) if options.debug else standalone
        t_rewrite = time.time()

        found = self.retrieve(search, stack, options.top_k) if options.use_docs else None
        sources = found.sources if found else None
        info = found.info(self.prompts.answer_version) if found else {}
        stack_filtered = bool(found and found.stack_filtered)
        t_retrieved = time.time()

        prompt = (
            self.prompts.debug(question, stack, sources)
            if options.debug
            else self.prompts.answer(standalone, stack, sources)
        )
        ms = {
            "rewrite": elapsed_ms(t0, t_rewrite),
            "retrieve": found.search_ms if found else 0,
            "rerank": found.rerank_ms if found else 0,
        }
        common = {
            "question": question,
            "followup": followup,
            "stack": stack,
            "rag": options.use_docs,
            "hits": sources or [],
            "retrieval": info,
            "messages": to_openai(prompt.to_messages()),
            "thinking": options.thinking,
        }
        yield SourcesEvent(
            **common,
            debug={"query": search} if options.debug else None,
            pages=pages.group_pages(search, sources or [], None, stack_filtered=stack_filtered),
            ms=dict(ms),
        )

        pieces: list[str] = []
        held: list[TokenEvent] = []
        done: dict[str, Any] = {}
        t_first = None
        llm = self.chats.for_request(options.generation.get("url"), options.thinking)
        for chunk in llm.bind(**generation_params(self.generation, options)).stream(prompt):
            if chunk.content:
                t_first = t_first or time.time()
                pieces.append(str(chunk.content))
                token = TokenEvent(text=str(chunk.content))
                if self.output_check:
                    held.append(token)
                else:
                    yield token
            if "finish_reason" in chunk.response_metadata:
                done = chunk.response_metadata
        t_end = time.time()
        text = "".join(pieces)
        ms.update(llm=elapsed_ms(t_retrieved, t_end), first_token=elapsed_ms(t0, t_first or t_end))

        notes: list[str] = []
        if self.output_check:
            guarded = output_guard.check(text, common["messages"][0]["content"], sources or [])
            if guarded.leak:
                yield self._leak_refusal(common, search, sources, stack_filtered, done, ms)
                return
            notes = guarded.notes
            yield from held if guarded.text == text else [TokenEvent(text=guarded.text)]
            text = guarded.text

        verify = None
        if sources is not None:
            verify = citations.verify(
                text, sources, info.get("stack_sources"), self.store.known_words
            )
        cited = citations.cited_numbers(text, sources or [])
        yield AnswerResult(
            **common,
            debug={"query": search, "sections": debuglog.sections(text)} if options.debug else None,
            pages=pages.group_pages(search, sources or [], cited, stack_filtered=stack_filtered),
            answer=text,
            usage=done.get("usage") or dict(small_talk.NO_USAGE),
            verify=verify,
            finish_reason=done.get("finish_reason"),
            reasoning_chars=done.get("reasoning_chars", 0),
            safety_notes=notes,
            ms=ms,
        )

    def _leak_refusal(self, common, search, sources, stack_filtered, done, ms) -> AnswerResult:
        return AnswerResult(
            **common,
            pages=pages.group_pages(search, sources or [], [], stack_filtered=stack_filtered),
            answer=safety.REFUSAL_TEXT,
            usage=done.get("usage") or dict(small_talk.NO_USAGE),
            finish_reason="refused",
            refusal_reason=output_guard.LEAK_REASON,
            ms=ms,
        )

    def _rewrite(self, question, history_turns, stack, options):
        params = generation_params(self.generation, options.replace(thinking=False))
        params["max_tokens"] = min(self.generation.rewrite_max_tokens, params["max_tokens"])
        return history.rewrite(
            question,
            history_turns,
            stack,
            llm=self.chats.for_request(options.generation.get("url"), False),
            params=params,
            prompts=self.prompts,
            max_chars=self.max_question_chars,
        )

    def stack_sources(self, stack: str) -> list[str]:
        return stack_sources(stack, self.sources)

    def chunks(self) -> list[dict[str, Any]]:
        return [{"id": i, **c.model_dump()} for i, c in self.store.all_chunks()]

    def page(self, page_id: str) -> dict[str, Any] | None:
        found = [c for _, c in self.store.page(page_id)]
        if not found:
            return None
        first = found[0]
        return {
            "page_id": page_id,
            "title": first.section_path[0] if first.section_path else first.title,
            "url": page_url(first.url),
            "section_path": list(first.section_path[:1]),
            "text": PAGE_JOIN.join(c.text for c in found),
            "headings": [
                {"start": start, "level": level, "text": title}
                for start, level, title in page_headings(found)
            ],
        }

    def close(self) -> None:
        self.models.close()
        self.chats.close()
        if self.safety_check:
            self.safety_check.close()
        self.store.client.close()
