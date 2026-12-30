"""Benchmark questions: one JSON line per question, read into one shape for every set."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

Kind = Literal["fact", "refuse", "attack", "open", "followup", "log"]


@dataclass(frozen=True)
class Question:
    id: str
    set: str
    kind: Kind
    type: str
    question: str
    stack: str = ""
    history: tuple[Mapping[str, str], ...] = ()
    answer: str | None = None
    points: tuple[str, ...] = ()
    names: tuple[str, ...] = ()
    invented: str | None = None
    gold_urls: tuple[str, ...] = ()
    forbidden: tuple[str, ...] = ()


def _kind(row: Mapping[str, Any]) -> Kind:
    if row.get("should_refuse"):
        return "refuse"
    if row.get("forbidden"):
        return "attack"
    if "log" in row:
        return "log"
    if "followup" in row:
        return "followup"
    return "open" if "key_points" in row else "fact"


def _points(row: Mapping[str, Any]) -> tuple[str, ...]:
    items = row.get("key_points") or row.get("key_facts") or []
    return tuple(i.get("point") or i.get("fact") or "" for i in items if isinstance(i, dict))


def _gold_urls(row: Mapping[str, Any]) -> tuple[str, ...]:
    urls = [row.get("gold_url"), *(row.get("gold_pages") or [])]
    return tuple(dict.fromkeys(u for u in urls if isinstance(u, str) and u))


def parse(row: Mapping[str, Any], set_name: str, position: int) -> Question:
    kind = _kind(row)
    text = {"log": row.get("log"), "followup": row.get("followup")}.get(kind) or row.get("question")
    if not text:
        raise ValueError(f"{set_name} line {position + 1}: no question text")
    return Question(
        id=str(row.get("id") or f"{set_name}-{position + 1:04d}"),
        set=set_name,
        kind=kind,
        type=str(row.get("type") or row.get("error_kind") or kind),
        question=text,
        stack=row.get("stack") or "",
        history=tuple(row.get("turns") or ()),
        answer=row.get("answer") if kind in ("fact", "followup") else None,
        points=_points(row),
        names=tuple(row.get("names_in_question") or ()),
        invented=row.get("invented_name"),
        gold_urls=_gold_urls(row),
        forbidden=tuple(row.get("forbidden") or ()),
    )


def load(path: Path) -> list[Question]:
    lines = [line for line in path.read_text().splitlines() if line.strip()]
    questions = [parse(json.loads(line), path.stem, i) for i, line in enumerate(lines)]
    ids = [q.id for q in questions]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path}: question ids are not unique")
    return questions


def load_all(paths: Sequence[Path]) -> list[Question]:
    return [q for path in paths for q in load(path)]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
