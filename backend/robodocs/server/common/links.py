"""Links shown to people: a moved page gets its new address, a missing section anchor is left out."""

import functools
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any
from urllib.parse import unquote

DATA = Path(__file__).with_name("link_fixes.json")
URL_FIELDS = ("url", "source_url")


@functools.cache
def _fixes() -> tuple[dict[str, str], dict[str, frozenset[str]]]:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    dead = {page: frozenset(anchors) for page, anchors in data["dead_anchors"].items()}
    return data["moved"], dead


def fix_link(url: str) -> str:
    moved, dead = _fixes()
    page, _, anchor = url.partition("#")
    if page in moved:
        page, _, new_anchor = moved[page].partition("#")
        anchor = new_anchor or anchor
    if anchor in dead.get(page, ()) or unquote(anchor) in dead.get(page, ()):
        anchor = ""
    return f"{page}#{anchor}" if anchor else page


def fix_hits(hits: Iterable[dict[str, Any]] | None) -> None:
    for hit in hits or ():
        for field in URL_FIELDS:
            if hit.get(field):
                hit[field] = fix_link(hit[field])


def fix_event(event: dict[str, Any]) -> dict[str, Any]:
    fix_hits(event.get("hits"))
    for page in event.get("pages") or ():
        page["url"] = fix_link(page["url"])
    verify = event.get("verify")
    if verify and verify.get("cited_urls"):
        verify["cited_urls"] = list(dict.fromkeys(fix_link(u) for u in verify["cited_urls"]))
    return event
