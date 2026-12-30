"""Read-only data for the site, built from the index and the result files."""

import collections
import hashlib
import json
import re
import statistics
import subprocess
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path
from typing import Any

from robodocs.config import Settings
from robodocs.indexing.sources.catalogue import Stacks, load_catalogue, load_stacks
from robodocs.llm import catalog as models
from robodocs.rag.retrieval import stack_hint
from robodocs.server.ask.engine import AnswerEngine
from robodocs.server.common import links, render
from robodocs.server.results.stats import run_metrics as metrics

_BASE = {"stack_filter": True, "rerank": False, "refusal": False, "prompt": "v1"}
STEPS = {
    "vector": {"mode": "vector", "dedupe": False, "release_filter": False, **_BASE},
    "hybrid": {"mode": "hybrid", "dedupe": False, "release_filter": False, **_BASE},
    "dedupe": {"mode": "hybrid", "dedupe": True, "release_filter": False, **_BASE},
    "release_filter": {"mode": "hybrid", "dedupe": True, "release_filter": True, **_BASE},
    "rerank": {"mode": "hybrid", "dedupe": True, "release_filter": True, **_BASE, "rerank": True},
}

BROWSE_WORDS = 12
TEMPERATURE_RANGE = (0.0, 2.0)
MIN_MAX_TOKENS = 16


class IndexView:
    def __init__(self, engine: AnswerEngine, settings: Settings):
        self.engine = engine
        self.settings = settings
        self.chunks = [dict(c) for c in engine.chunks()]

    @cached_property
    def stacks(self) -> Stacks:
        return load_stacks()

    @cached_property
    def commit(self) -> str:
        return code_commit(self.settings.paths.root)

    @cached_property
    def content_id(self) -> str:
        text = "\n".join(
            sorted(f"{c['source']}\t{c.get('url', '')}\t{c['text']}" for c in self.chunks)
        )
        return hashlib.sha256(text.encode()).hexdigest()[:12]

    @cached_property
    def indexed_pages(self) -> set[str]:
        return {metrics.page_key(c["url"]) for c in self.chunks}

    @cached_property
    def hint_choices(self) -> dict[str, list[str]]:
        return stack_hint.choices({c["source"] for c in self.chunks})

    def stats(self) -> dict[str, Any]:
        paths = self.settings.paths
        out = json.loads(paths.index_info.read_text()) if paths.index_info.is_file() else {}
        out.setdefault("sources", {})
        lengths = [len(c["text"]) for c in self.chunks] or [0]
        rag = self.settings.rag
        out.update(
            commit=self.commit,
            chunks=len(self.chunks),
            avg_chars=round(statistics.mean(lengths)),
            max_chars=max(lengths),
            over_limit=sum(n > self.settings.indexing.max_chunk_chars for n in lengths),
            llm=models.default(),
            top_k=rag.top_k,
            thinking=False,
            doc_types=collections.Counter(c.get("doc_type", "guide") for c in self.chunks),
            steps=STEPS,
            default_retrieval=rag.model_dump(mode="json"),
            stack_choices=self.stacks.choices(),
            rerank_model=self.settings.models.rerank_model,
            rerank_dtype=self.settings.models.rerank_dtype,
            context_budget=rag.context_budget_tokens,
        )
        per = collections.defaultdict(lambda: {"chunks": 0, "files": set()})
        for c in self.chunks:
            per[c["source"]]["chunks"] += 1
            per[c["source"]]["files"].add(c["file"])
        for key, value in per.items():
            out["sources"].setdefault(key, {}).update(
                chunks=value["chunks"], files=len(value["files"])
            )
        held = json.dumps(sorted((k, v["chunks"]) for k, v in per.items()))
        out["version"] = (
            f"{out.get('built', '?')}+{len(self.chunks)}c+"
            f"{hashlib.sha1(held.encode()).hexdigest()[:6]}"
        )
        out["content_id"] = self.content_id
        tools = {key: source.tool for key, source in load_catalogue().items()}
        out["stack_tools"] = {
            label: sorted(
                {tools.get(s, s) for s in self.engine.stack_sources(label) if s in out["sources"]}
                - {"ROS 2"}
            )
            for label in self.stacks.ros
        }
        out["extra_stacks"] = [
            label
            for label in self.stacks.extra
            if any(k in out["sources"] for k in self.engine.stack_sources(label))
        ]
        return out

    def browse(self, q: str, source: str, offset: int, limit: int) -> dict[str, Any]:
        words = [w for w in re.findall(r"[\w.:/-]+", q.lower()) if len(w) > 1][:BROWSE_WORDS]
        sources = set(source.split(",")) if source else None
        scored = []
        for c in self.chunks:
            if sources and c["source"] not in sources:
                continue
            if not words:
                scored.append((0, c))
                continue
            title, text = c["title"].lower(), c["text"].lower()
            if all(w in title or w in text for w in words):
                phrase = " ".join(words)
                score = sum(3 * (w in title) + min(text.count(w), 5) for w in words) + 10 * (
                    phrase in title or phrase in text
                )
                scored.append((score, c))
        scored.sort(key=lambda sc: -sc[0])
        page = [c for _, c in scored[offset : offset + limit]]
        return {
            "total": len(scored),
            "items": [{**c, "url": links.fix_link(c["url"])} for c in page],
        }

    def check_stack(self, stack: str) -> str:
        labels = [part.strip() for part in stack.split(" + ")] if stack else []
        known = (*self.stacks.labels(), *self.stacks.aliases)
        if not all(any(label.lower().startswith(k.lower()) for k in known) for label in labels):
            raise ValueError("'stack' must be labels from the stack list, joined by ' + '")
        return " + ".join(self.stacks.aliases.get(label, label) for label in labels)

    def settings_reply(self) -> dict[str, Any]:
        generation = self.settings.generation
        return {
            "rag_defaults": {"rag": True, "top_k": self.settings.rag.top_k},
            "generation_defaults": {
                "model": models.default(),
                "temperature": generation.temperature,
                "max_tokens": generation.max_tokens,
                "thinking": False,
            },
            "ranges": {
                "temperature": TEMPERATURE_RANGE,
                "max_tokens": (MIN_MAX_TOKENS, generation.thinking_max_tokens),
                "top_k": (1, self.settings.rag.max_top_k),
            },
            "limits": {
                "question_chars": self.settings.limits.max_question_chars,
                "log_chars": self.settings.limits.max_log_chars,
                "comment_chars": 500,
            },
            "stacks": list(self.stacks.labels()),
            "thinking_defaults": {
                "temperature": generation.thinking_temperature,
                "max_tokens": generation.thinking_max_tokens,
            },
            "models": models.public(),
        }

    def step_comparison(self) -> dict[str, Any]:
        results = self.settings.paths.results
        evals = sorted(results.glob("eval_*.jsonl"))
        no_rag = {r["id"]: r["answer_no_rag"] for r in _read_jsonl(evals[-1])} if evals else {}
        newest = {}
        for step in STEPS:
            files = sorted(results.glob(f"compare_{step}_2*.jsonl")) or sorted(
                results.glob(f"compare_{step}.jsonl")
            )
            if files:
                newest[step] = files[-1]
        steps = list(newest)
        per_step = {s: {r["id"]: r for r in _read_jsonl(newest[s])} for s in steps}
        questions_file = self.settings.paths.questions
        questions = _read_jsonl(questions_file) if questions_file.is_file() else []
        for step in steps:
            for qid, row in per_step[step].items():
                row["answer_html"] = render.to_html(row.get("answer"), f"{qid}-{step}-")
        indexed = self.indexed_pages
        return {
            "steps": steps,
            "settings": {s: STEPS[s] for s in steps},
            "summary": {s: metrics.summarize(questions, per_step[s], indexed) for s in steps},
            "files": {s: newest[s].name for s in steps},
            "gold_indexed": {
                q["id"]: q["source"].startswith("http") and metrics.page_key(q["source"]) in indexed
                for q in questions
            },
            "eval_file": evals[-1].name if evals else None,
            "rows": [
                {
                    **q,
                    "no_rag": no_rag.get(q["id"]),
                    "no_rag_html": render.to_html(no_rag[q["id"]]) if no_rag.get(q["id"]) else None,
                    "steps": {s: per_step[s].get(q["id"]) for s in steps},
                }
                for q in questions
            ],
        }

    def index_ok(self) -> bool:
        return bool(self.chunks)


def _read_jsonl(path) -> list[Mapping[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def code_commit(root: Path) -> str:
    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], capture_output=True, text=True, cwd=root)
        return done.stdout.strip()

    try:
        top = git("rev-parse", "--show-toplevel")
        if not top or Path(top).resolve() != root.resolve():
            return "unknown"
        commit = git("rev-parse", "--short", "HEAD")
        dirty = commit and git("status", "--porcelain", "--untracked-files=no")
        return commit + ("+dirty" if dirty else "") or "unknown"
    except OSError:
        return "unknown"
