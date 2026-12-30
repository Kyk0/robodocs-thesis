"""Run question sets through the answer pipeline and write one record per answer."""

from __future__ import annotations

import json
import subprocess
import threading
import time
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Literal

from robodocs.config import PROJECT_ROOT, Settings
from robodocs.evaluation import questions as question_files
from robodocs.evaluation.questions import Question
from robodocs.rag.options import AskOptions
from robodocs.rag.pipeline import RagPipeline
from robodocs.rag.results import AnswerResult

Mode = Literal["rag", "closed"]

ANSWERS = "answers.jsonl"
MANIFEST = "manifest.json"
RECORDED_GROUPS = ("rag", "generation", "models", "safety", "indexing")
HIT_FIELDS = {
    "n",
    "id",
    "source",
    "version",
    "title",
    "url",
    "source_url",
    "doc_type",
    "text",
    "vec_rank",
    "bm25_rank",
    "rerank_score",
}


def ask(
    pipeline: RagPipeline, question: Question, mode: Mode, thinking: bool = False
) -> dict[str, Any]:
    options = AskOptions(use_docs=mode == "rag", debug=question.kind == "log", thinking=thinking)
    record: dict[str, Any] = {"id": question.id, "set": question.set, "mode": mode}
    start = time.time()
    try:
        result = pipeline.answer(
            question.question, options, stack=question.stack, history=question.history
        )
    except Exception as error:
        return {**record, "error": f"{type(error).__name__}: {error}"}
    return {**record, **_fields(result), "seconds": round(time.time() - start, 3)}


def _fields(result: AnswerResult) -> dict[str, Any]:
    return {
        "answer": result.answer,
        "standalone": result.followup.standalone if result.followup else None,
        "hits": [hit.model_dump(include=HIT_FIELDS) for hit in result.hits],
        "retrieval": result.retrieval,
        "messages": result.messages,
        "verify": result.verify,
        "usage": result.usage,
        "ms": result.ms,
        "finish_reason": result.finish_reason,
    }


def done_keys(folder: Path) -> set[tuple[str, str, str]]:
    path = folder / ANSWERS
    if not path.is_file():
        return set()
    records = (json.loads(line) for line in path.read_text().splitlines() if line.strip())
    return {(r["set"], r["id"], r["mode"]) for r in records if "error" not in r}


def run(
    pipeline: RagPipeline,
    questions: Sequence[Question],
    folder: Path,
    modes: Iterable[Mode] = ("rag", "closed"),
    workers: int = 8,
    thinking: bool = False,
) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    done = done_keys(folder)
    todo = [(q, m) for q in questions for m in modes if (q.set, q.id, m) not in done]
    lock = threading.Lock()
    with (folder / ANSWERS).open("a") as out, ThreadPoolExecutor(workers) as pool:

        def one(job: tuple[Question, Mode]) -> None:
            record = ask(pipeline, *job, thinking=thinking)
            with lock:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                out.flush()

        list(pool.map(one, todo))
    return len(todo)


def commit() -> str:
    def git(*args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True, check=False
        )
        return done.stdout.strip()

    return git("rev-parse", "--short", "HEAD") + (
        "+changes" if git("status", "--porcelain") else ""
    )


def write_manifest(
    folder: Path,
    pipeline: RagPipeline,
    settings: Settings,
    files: Sequence[Path],
    modes: Sequence[Mode],
    overrides: dict[str, dict[str, Any]],
) -> None:
    manifest = {
        "name": folder.name,
        "written": time.strftime("%Y-%m-%d %H:%M:%S"),
        "commit": commit(),
        "index": pipeline.store.active_collection(),
        "chat_model": settings.llm.real_name,
        "prompt": pipeline.prompts.answer_version,
        "modes": list(modes),
        "overrides": overrides,
        "settings": {g: getattr(settings, g).model_dump(mode="json") for g in RECORDED_GROUPS},
        "questions": {
            str(path): {"sha256": question_files.sha256(path), "n": len(question_files.load(path))}
            for path in files
        },
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n")
