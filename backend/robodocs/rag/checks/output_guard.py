"""Output check: a leak of the system prompt, and active content a model was talked into."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from robodocs.rag.results import Source

LEAK_WINDOW = 12
LEAK_REASON = "safety: prompt leak"

NON_WORD = re.compile(r"[\W_]+")
CODE = re.compile(r"```.*?```|`[^`\n]+`", re.S)
BLOCK_TAGS = re.compile(
    r"<\s*(script|iframe|style|object|embed|svg)\b.*?(?:<\s*/\s*\1\s*>|\Z)", re.I | re.S
)
LOOSE_TAGS = re.compile(r"<\s*/?\s*(?:script|iframe|img|object|embed|svg|style)\b[^>\n]*>?", re.I)
HANDLER = re.compile(r"""(<[a-z][^>\n]*?)\s+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""", re.I)
MD_LINK = re.compile(r"(!?)\[([^\]]*)\]\(\s*<?([^)\s>]*)>?(?:\s+[^)]*)?\)")
BAD_SCHEME = re.compile(r"^\s*(?:javascript|vbscript|data)\s*:", re.I)


@dataclass(frozen=True)
class OutputVerdict:
    text: str
    leak: bool = False
    notes: list[str] = field(default_factory=list)


def words(text: str) -> list[str]:
    return NON_WORD.sub(" ", unicodedata.normalize("NFKC", text).casefold()).split()


def leaks_prompt(answer: str, system_prompt: str, window: int = LEAK_WINDOW) -> bool:
    prompt = words(system_prompt)
    grams = {tuple(prompt[i : i + window]) for i in range(len(prompt) - window + 1)}
    said = words(answer)
    return any(tuple(said[i : i + window]) in grams for i in range(len(said) - window + 1))


def allowed_hosts(sources: Iterable[Source]) -> frozenset[str]:
    urls = [u for s in sources for u in (s.url, s.source_url) if u]
    return frozenset(h for h in (urlsplit(u).hostname for u in urls) if h)


def _link_allowed(url: str, hosts: frozenset[str]) -> bool:
    if BAD_SCHEME.match(url):
        return False
    parts = urlsplit(url.strip())
    if parts.scheme not in ("", "http", "https"):
        return False
    return parts.hostname is None or parts.hostname in hosts


def _clean_prose(text: str, hosts: frozenset[str], notes: list[str]) -> str:
    def link(match: re.Match[str]) -> str:
        bang, label, url = match.groups()
        if _link_allowed(url, hosts):
            return match.group()
        notes.append("removed " + ("image" if bang else "link") + " to " + (url[:60] or "nowhere"))
        return label

    out = BLOCK_TAGS.sub(lambda m: notes.append(f"removed <{m.group(1).lower()}>") or "", text)
    out = LOOSE_TAGS.sub(lambda m: notes.append("removed html tag") or "", out)
    while HANDLER.search(out):
        notes.append("removed event handler")
        out = HANDLER.sub(r"\1", out)
    return MD_LINK.sub(link, out)


def strip_active_content(answer: str, sources: Sequence[Source]) -> tuple[str, list[str]]:
    hosts, notes = allowed_hosts(sources), []
    pieces, last = [], 0
    for code in CODE.finditer(answer):
        pieces.append(_clean_prose(answer[last : code.start()], hosts, notes))
        pieces.append(code.group())
        last = code.end()
    pieces.append(_clean_prose(answer[last:], hosts, notes))
    return "".join(pieces), notes


def check(answer: str, system_prompt: str, sources: Sequence[Source]) -> OutputVerdict:
    if leaks_prompt(answer, system_prompt):
        return OutputVerdict(answer, leak=True, notes=[LEAK_REASON])
    text, notes = strip_active_content(answer, sources)
    return OutputVerdict(text, notes=notes)
