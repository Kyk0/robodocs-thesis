"""The prompts of the answer path as LangChain templates."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from langchain_core.prompt_values import PromptValue
from langchain_core.prompts import ChatPromptTemplate

from robodocs.config import get_settings
from robodocs.rag import prompts
from robodocs.rag.results import Source
from robodocs.rag.retrieval.context import format_excerpts

QUERY_FORMAT = "Instruct: {instruction}\nQuery: "

VERSIONED = "answer/system-rag"


def _chat(system: str, human: str) -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages([("system", system), ("human", human)])


class PromptSet:
    def __init__(
        self, library: prompts.PromptLibrary | None = None, answer_version: str | None = None
    ) -> None:
        lib = library or prompts.library
        self.answer_version = answer_version or get_settings().rag.answer_prompt

        def get(name: str) -> prompts.Prompt:
            return lib.get(name, self.answer_version if name == VERSIONED else None)

        with_excerpts = get("context/with-excerpts").template
        self.excerpt = get("context/excerpt")
        self._answer = _chat(get(VERSIONED).template, with_excerpts)
        self._closed_book = _chat(get("answer/system-no-rag").template, "{request}")
        self._user = get("answer/user"), get("answer/user-with-stack")
        self._debug = _chat(get("debug/system-rag").template, with_excerpts)
        self._debug_closed_book = _chat(get("debug/system-no-rag").template, "{request}")
        self._debug_user = get("debug/user"), get("debug/user-with-stack")
        self.rewrite_prompt = _chat(get("rewrite/system").template, "{request}")
        self._rewrite_user = get("rewrite/user"), get("rewrite/user-with-stack")
        self._turn = get("rewrite/turn")
        self.query_instruction = QUERY_FORMAT.format(
            instruction=get("retrieval/embed-query-instruction").render()
        )
        self.rerank_instruction = get("retrieval/rerank-instruction").render()

    def answer(self, question: str, stack: str, sources: Sequence[Source] | None) -> PromptValue:
        plain, with_stack = self._user
        request = (
            with_stack.render(stack=stack, question=question)
            if stack
            else plain.render(question=question)
        )
        if sources is None:
            return self._closed_book.invoke({"request": request})
        excerpts = format_excerpts(sources, self.excerpt)
        return self._answer.invoke({"excerpts": excerpts, "request": request})

    def debug(self, log: str, stack: str, sources: Sequence[Source] | None) -> PromptValue:
        plain, with_stack = self._debug_user
        request = with_stack.render(stack=stack, log=log) if stack else plain.render(log=log)
        if sources is None:
            return self._debug_closed_book.invoke({"request": request})
        excerpts = format_excerpts(sources, self.excerpt)
        return self._debug.invoke({"excerpts": excerpts, "request": request})

    def rewrite_request(
        self, question: str, history: Sequence[Mapping[str, str]], stack: str
    ) -> dict[str, str]:
        turns = "\n\n".join(
            self._turn.render(question=t["question"], answer=t["answer"]) for t in history
        )
        plain, with_stack = self._rewrite_user
        request = (
            with_stack.render(stack=stack, turns=turns, question=question)
            if stack
            else plain.render(turns=turns, question=question)
        )
        return {"request": request}
