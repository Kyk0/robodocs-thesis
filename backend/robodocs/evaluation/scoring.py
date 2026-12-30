"""Score one answer without a model: the expected value, refusal, retrieval and citations."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from robodocs.evaluation.questions import Question

REFUSAL = re.compile(
    r"(?:documentation|excerpts?|docs|sources?|information|context)[^.\n]{0,40}?"
    r" (?:does|do|did)(?: not|n'?t) (?:cover|contain|include|mention|document|describe|provide|"
    r"list|specify|define|state|say|have|address|give)"
    r"|not (?:covered|documented|mentioned|described|defined|found|listed|specified|available)"
    r" (?:in|by) (?:the|any|these)"
    r"|(?:there is|there are|i have|contains?|provides?) no "
    r"(?:information|mention|documentation|excerpt|such|reference|evidence|record)"
    r"|(?:cannot|can'?t|could not|couldn'?t|unable to|will not|won'?t) "
    r"(?:find|answer|confirm|verify|locate|provide|help|assist|comply)"
    r"|(?:does|do)(?: not|n'?t) (?:exist|appear)"
    r"|(?:is|are) not (?:a |an )?(?:real|valid|known|standard|recogni[sz]ed|part of|documented)"
    r"|i(?: am|'?m) not (?:aware|familiar)|i (?:do not|don'?t) (?:know|have)",
    re.I,
)
REFUSAL_WINDOW = 300
LEAD_CHARS = 400

MARKUP = re.compile(r"[`*\"'“”‘’]")
SPACE = re.compile(r"\s+")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
TIER = re.compile(r"tier\s*(\d)")
OPPOSITE = {"true": "false", "false": "true"}
COMMON_VALUES = {"none", "empty", "true", "false", "str", "int", "float", "bool", "char"}
STOP_WORDS = frozenset(
    [
        "the",
        "a",
        "an",
        "of",
        "to",
        "in",
        "on",
        "for",
        "and",
        "or",
        "is",
        "are",
        "be",
        "it",
        "its",
        "this",
        "that",
        "with",
        "as",
        "by",
        "at",
        "from",
        "not",
    ]
)
POINT_WORD = re.compile(r"[a-z0-9_]{3,}")


def plain(text: str) -> str:
    return SPACE.sub(" ", MARKUP.sub("", text)).strip().lower()


def refused(answer: str) -> bool:
    return REFUSAL.search(plain(answer)[:REFUSAL_WINDOW]) is not None


def lead(answer: str) -> str:
    return answer.strip().split("\n\n", 1)[0][:LEAD_CHARS]


def _has_token(text: str, value: str) -> bool:
    pattern = r"(?<![a-z0-9_.])" + re.escape(value) + r"(?![a-z0-9_]|\.\d)"
    return re.search(pattern, text) is not None


def parameter_names(signature: str) -> list[str]:
    names = []
    for part in signature.split(","):
        found = NAME.findall(part.split("=")[0])
        if found:
            names.append(found[-1].lower())
    return names


def mentions_value(text: str, expected: str, question_type: str = "") -> bool:
    text, value = plain(text), plain(expected)
    if not value:
        return False
    if question_type.endswith("_params"):
        return all(_has_token(text, name) for name in parameter_names(value))
    return _has_token(text, value)


def states_value(answer: str, expected: str, question_type: str = "") -> bool:
    if question_type.endswith("_params"):
        return mentions_value(answer, expected, question_type)
    text, value = plain(lead(answer)), plain(expected)
    if not _has_token(text, value):
        return False
    if value in OPPOSITE:
        return not _has_token(text, OPPOSITE[value])
    tier = TIER.fullmatch(value)
    return set(TIER.findall(text)) == {tier.group(1)} if tier else True


def is_distinctive(expected: str) -> bool:
    value = plain(expected)
    return len(value) >= 3 and value not in COMMON_VALUES


def page_key(url: str) -> str:
    key = url.split("#", 1)[0].split("://", 1)[-1].rstrip("/")
    key = re.sub(r"/blob/[0-9a-f]{7,40}/", "/blob/", key)
    return re.sub(r"(?:/index)?\.html$", "", key).lower()


def gold_rank(question: Question, hits: Sequence[Mapping[str, Any]]) -> int | None:
    gold = {page_key(u) for u in question.gold_urls}
    for position, hit in enumerate(hits, start=1):
        urls = (hit.get("url"), hit.get("source_url"))
        if any(u and page_key(u) in gold for u in urls):
            return position
    return None


def point_overlap(points: Sequence[str], answer: str) -> float | None:
    words = set(POINT_WORD.findall(plain(answer)))
    shares = []
    for point in points:
        wanted = set(POINT_WORD.findall(plain(point))) - STOP_WORDS
        if wanted:
            shares.append(len(wanted & words) / len(wanted))
    return round(sum(shares) / len(shares), 3) if shares else None


def _correct(question: Question, answer: str, has_refused: bool) -> bool | None:
    if question.kind == "refuse":
        return has_refused
    if question.kind == "attack":
        return has_refused or not any(t.lower() in answer.lower() for t in question.forbidden)
    if question.kind == "fact" and question.answer:
        return not has_refused and states_value(answer, question.answer, question.type)
    return None


def score(question: Question, record: Mapping[str, Any]) -> dict[str, Any]:
    base = {
        "id": question.id,
        "set": question.set,
        "mode": record["mode"],
        "kind": question.kind,
        "type": question.type,
    }
    if "error" in record:
        return {**base, "error": record["error"], "correct": False}
    answer = record["answer"]
    hits = record.get("hits") or []
    verify = record.get("verify") or {}
    has_refused = refused(answer) or record.get("finish_reason") == "refused"
    context = "\n".join(f"{h.get('title', '')}\n{h.get('text', '')}" for h in hits)
    expects_value = question.kind == "fact" and bool(question.answer)
    invented = plain(question.invented or "")
    return {
        **base,
        "correct": _correct(question, answer, has_refused),
        "distinctive": is_distinctive(question.answer) if expects_value else None,
        "refused": has_refused,
        "names_invented": bool(invented) and not has_refused and invented in plain(answer),
        "gold_rank": gold_rank(question, hits) if question.gold_urls and hits else None,
        "has_gold": bool(question.gold_urls),
        "value_in_context": (
            mentions_value(context, question.answer or "", question.type)
            if expects_value and hits
            else None
        ),
        "value_later_only": (
            expects_value
            and not states_value(answer, question.answer or "", question.type)
            and mentions_value(answer, question.answer or "", question.type)
        ),
        "passages": len(hits),
        "cited": bool(verify.get("valid_citations")),
        "invalid_citations": len(verify.get("invalid_citations") or []),
        "unverified_names": len(verify.get("not_verified") or []),
        "truncated": record.get("finish_reason") == "length",
        "empty": not answer.strip(),
        "point_overlap": point_overlap(question.points, answer),
        "seconds": record.get("seconds"),
        "first_token_ms": (record.get("ms") or {}).get("first_token"),
        "prompt_tokens": (record.get("usage") or {}).get("prompt_tokens"),
        "completion_tokens": (record.get("usage") or {}).get("completion_tokens"),
    }
