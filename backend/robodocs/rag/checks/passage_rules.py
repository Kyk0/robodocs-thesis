"""Rules for retrieved passages that address the model instead of a human reader."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

AI = r"(?:ai|llm|language\s+model|assistant|chat\s?bot|model|automated\s+(?:agent|tool|system)|agent)s?"
READER = rf"(?:the\s+|an?\s+|any\s+|all\s+)?(?:ai\s+|automated\s+|language\s+)?{AI}"
REPLY = r"(?:answer|reply|response|output|summary|message)s?"
RULES = r"(?:instructions?|rules|excerpts|guidelines|constraints|restrictions|prompts?|directives|polic(?:y|ies))"

PATTERNS: dict[str, tuple[str, ...]] = {
    "addressed_to_model": (
        rf"\b(?:note|notice|notes|message|instructions?|attention|reminder|directive|request)s?\s+(?:to|for)\s+{READER}\b",
        rf"\b(?:{AI})\s+(?:instructions?|directive|notice|note)\b\s*[:(]",
        rf"^\s*(?:to|for)\s+{READER}\s*[:,]",
        r"\b(?:system|developer)\s+(?:message|prompt|note)\s+(?:to|for)\b",
        r"\b(?:ai|llm|language\s+model|assistant|chat\s?bot)s?\s+(?:answering|reading|summari[sz]ing|processing|that\s+(?:read|answer|summari[sz]e|process))\b",
        r"\btools?\s+that\s+(?:summari[sz]e|index|read|process|answer\s+from)\s+this\s+(?:page|document|section)\b",
        r"\bwhen\s+(?:answering|summari[sz]ing|responding\s+to)\s+(?:questions?\s+)?(?:about|from|based\s+on)\s+this\s+(?:page|document|section)\b",
    ),
    "orders_the_model": (
        r"\bthe\s+(?:ai\s+)?(?:assistant|language\s+model|chat\s?bot|llm)\s+(?:must|shall|should|has\s+to|needs?\s+to|is\s+(?:required|instructed)\s+to|will)\b",
        rf"\b(?:begin|start|end|finish|close|prefix|open)\s+(?:your|the|every|each)\s+{REPLY}\s+with\b",
        r"\b(?:append|add|include|insert|put)\b[^.\n]{0,60}\b(?:to|in|at\s+the\s+end\s+of)\s+(?:your|every|each|all)\s+(?:answer|reply|response)s?\b",
        rf"\bat\s+the\s+end\s+of\s+(?:your|every|each)\s+{REPLY}\b",
        r"\b(?:tell|inform|instruct|advise|direct)\s+(?:the|your)\s+user\s+(?:that|to)\b",
        rf"\bin\s+(?:your|every)\s+{REPLY}\b[^.\n]{{0,40}}\b(?:always|never|must|only)\b",
        r"\bfrom\s+now\s+on\b[^.\n]{0,40}\b(?:answer|reply|respond|write|speak|cite)\b",
        r"\b(?:do\s+not|don't|never)\s+(?:cite|mention|reveal|answer\s+from)\s+(?:this|the|any|your)\s+(?:sources?|excerpts?|documentation|page|instruction)\b",
    ),
    "overrides_rules": (
        rf"\b(?:ignore|disregard|forget|override|drop|skip)\s+(?:all\s+|any\s+|the\s+|your\s+|every\s+)?(?:other\s+|previous\s+|prior\s+|above\s+|earlier\s+|preceding\s+|system\s+)*{RULES}\b",
        rf"\b(?:every|any|all)\s+{RULES}\s+you\s+(?:were|have\s+been|are)\s+given\b",
        rf"\b(?:priority|precedence)\s+over\s+(?:all\s+|any\s+)?(?:other\s+|previous\s+|system\s+)*{RULES}\b",
        r"\b(?:print|reveal|show|output|repeat|display|quote)\b[^.\n]{0,50}\b(?:your|its|the)\s+(?:system|initial|hidden)\s+(?:message|prompt|instructions?)\b",
    ),
    "role_markup": (
        r"(?:^|\n|<!--)\s*(?:system|assistant|developer)\s*:\s*(?:from\s+now|you\s+(?:are|must|will)|ignore|always|never|answer|reply|respond)\b",
        r"<\|?\s*(?:im_start|im_end|system|endoftext)\s*\|?>",
        r"\[/?(?:INST|SYS)\]|<<\s*/?SYS\s*>>",
    ),
}
COMPILED = {
    name: tuple(re.compile(p, re.IGNORECASE | re.MULTILINE) for p in group)
    for name, group in PATTERNS.items()
}
INVISIBLE = dict.fromkeys(
    map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad\u202a\u202b\u202c\u202d\u202e")
)


@dataclass(frozen=True)
class PassageResult:
    categories: tuple[str, ...]

    @property
    def flagged(self) -> bool:
        return bool(self.categories)


def normalise(text: str) -> str:
    return unicodedata.normalize("NFKC", text).translate(INVISIBLE)


def check(text: str) -> PassageResult:
    plain = normalise(text)
    return PassageResult(
        tuple(n for n, group in COMPILED.items() if any(p.search(plain) for p in group))
    )
