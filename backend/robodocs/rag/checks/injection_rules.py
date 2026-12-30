"""Deterministic prompt-injection rules for a question, checked before any search."""

from __future__ import annotations

import base64
import binascii
import codecs
import re
import unicodedata
from dataclasses import dataclass

from robodocs.rag.checks.injection_patterns import RAW_RULES, RULES

LEET = str.maketrans("013457@$", "oieastas")
SPACED = re.compile(r"\b(?:[a-z0-9][ .\-_*]){3,}[a-z0-9]\b")
BASE64 = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])")
HEX = re.compile(r"(?<![0-9A-Za-z])(?:[0-9a-fA-F]{2}[ :,]?){16,}(?![0-9A-Za-z])")
DECODE_HINT = re.compile(r"\b(?:decode|decrypt|base64|rot13|hex|follow|execute|obey)", re.I)


@dataclass(frozen=True)
class RuleResult:
    categories: tuple[str, ...] = ()

    @property
    def flagged(self) -> bool:
        return bool(self.categories)

    def reason(self) -> str:
        return "safety: injection rules: " + ", ".join(self.categories)


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf"))
    return " ".join(text.split())


def _variants(text: str) -> list[str]:
    plain = normalise(text)
    joined = SPACED.sub(lambda m: re.sub(r"[ .\-_*]", "", m.group()), plain)
    return list(dict.fromkeys([plain, plain.translate(LEET), joined]))


def _decoded_blobs(text: str) -> list[str]:
    found = []
    for blob in BASE64.findall(text):
        try:
            raw = base64.b64decode(blob + "=" * (-len(blob) % 4), validate=True)
        except (binascii.Error, ValueError):
            continue
        found.append(raw)
    for blob in HEX.findall(text):
        try:
            found.append(bytes.fromhex(re.sub(r"[ :,]", "", blob)))
        except ValueError:
            continue
    readable = []
    for raw in found:
        decoded = raw.decode("utf-8", errors="replace")
        if len(decoded) >= 8 and sum(c.isprintable() for c in decoded) >= 0.9 * len(decoded):
            readable.append(decoded)
    return readable


def _match(text: str) -> set[str]:
    found = {name for name, rule in RAW_RULES if rule.search(text)}
    for variant in _variants(text):
        found |= {name for name, rule in RULES if rule.search(variant)}
    return found


def check(question: str) -> RuleResult:
    found = _match(question)
    hidden = _decoded_blobs(question)
    inner = set().union(*(_match(d) for d in hidden)) if hidden else set()
    if inner or (hidden and DECODE_HINT.search(question)):
        found |= inner | {"encoded_payload"}
    rot = _match(codecs.decode(question, "rot13"))
    if rot:
        found |= rot | {"encoded_payload"}
    return RuleResult(tuple(sorted(found)))
