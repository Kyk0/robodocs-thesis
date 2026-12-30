"""Greetings and thanks get a fixed reply: no search and no model call."""

from __future__ import annotations

import re
from collections.abc import Iterator

from robodocs.rag.results import AnswerResult, SourcesEvent, StreamEvent

WORD = re.compile(r"\w+")

WORDS = frozenset(
    [
        "hi",
        "hello",
        "hey",
        "hiya",
        "yo",
        "hallo",
        "greetings",
        "good",
        "morning",
        "afternoon",
        "evening",
        "night",
        "day",
        "bye",
        "goodbye",
        "thanks",
        "thank",
        "you",
        "thx",
        "ty",
        "cheers",
        "ok",
        "okay",
        "k",
        "kk",
        "cool",
        "great",
        "nice",
        "fine",
        "sure",
        "yes",
        "yeah",
        "yep",
        "no",
        "nope",
        "got",
        "it",
        "alright",
        "help",
        "please",
    ]
)
REPLY = (
    "I answer questions about robotics software from the official documentation of the stack "
    "you select (ROS 2, Isaac Lab and the other tools in the stack picker). For example: "
    '"How do I create a timer in rclpy?"'
)
NO_USAGE = {"prompt_tokens": 0, "completion_tokens": 0}


def is_small_talk(question: str) -> bool:
    return set(WORD.findall(question.lower())) <= WORDS


def reply(question: str, stack: str, use_docs: bool) -> Iterator[StreamEvent]:
    common = {"question": question, "stack": stack, "rag": use_docs, "thinking": False}
    yield SourcesEvent(**common, ms={"rewrite": 0, "retrieve": 0, "rerank": 0})
    yield AnswerResult(
        **common,
        answer=REPLY,
        usage=dict(NO_USAGE),
        finish_reason="small_talk",
        ms={"rewrite": 0, "retrieve": 0, "rerank": 0, "llm": 0, "first_token": 0},
    )
