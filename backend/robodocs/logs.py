"""Logging, the request counters and the messages for failed requests."""

import collections
import json
import socket
import sqlite3
import sys
import threading
import time
import urllib.error

from qdrant_client.http.exceptions import ApiException, ResponseHandlingException

from robodocs.llm.errors import ModelServerResponseError, ModelServerUnavailable

_print_lock = threading.Lock()


def log(event, **fields):
    line = json.dumps(
        {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": event, **fields}, ensure_ascii=False
    )
    with _print_lock:
        print(line, file=sys.stdout, flush=True)


_query_lock = threading.Lock()


def query_log(path, **fields):
    line = json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **fields}, ensure_ascii=False)
    try:
        with _query_lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
    except OSError as e:
        log("query_log_failed", error=type(e).__name__)


KNOWN_PATHS = {
    "/",
    "/health",
    "/metrics",
    "/api/stats",
    "/api/chunks",
    "/api/retrieve",
    "/api/ask",
    "/api/ask/stream",
    "/api/ask/compare",
    "/api/answers/{answer_id}/rating",
    "/api/pages/{page_id}",
    "/api/settings",
    "/api/examples",
    "/api/stack-hint",
    "/api/ops-metrics",
    "/api/results/steps",
    "/api/results/bundles",
    "/api/results/bundles/{name}",
    "/api/results/paired",
    "/api/results/summary",
    "/api/results/modes-comparison",
}
STAGES = ("rewrite", "retrieve", "rerank", "llm", "first_token", "total")


class Metrics:
    def __init__(self):
        self.lock = threading.Lock()
        self.started = time.time()
        self.requests = collections.Counter()
        self.errors = collections.Counter()
        self.answers = collections.Counter()
        self.tokens = collections.Counter()
        self.stage_ms = collections.Counter()
        self.recent = collections.deque(maxlen=500)
        self.ratings = collections.Counter()

    def request(self, path, status):
        with self.lock:
            self.requests[(path if path in KNOWN_PATHS else "other", status)] += 1

    def error(self, kind):
        with self.lock:
            self.errors[kind] += 1

    def answer(self, finish_reason, usage, ms, rewrite_usage=None):
        with self.lock:
            self.answers[finish_reason or "unknown"] += 1
            self.tokens["prompt"] += usage.get("prompt_tokens") or 0
            self.tokens["completion"] += usage.get("completion_tokens") or 0
            if rewrite_usage:
                self.tokens["rewrite_prompt"] += rewrite_usage.get("prompt_tokens") or 0
                self.tokens["rewrite_completion"] += rewrite_usage.get("completion_tokens") or 0
            for s in STAGES:
                self.stage_ms[s] += ms.get(s, 0)
            self.recent.append(ms.get("total", 0))

    def rating(self, value):
        with self.lock:
            self.ratings[value] += 1

    def text(self, gauges):
        with self.lock:
            out = [
                "# Counters since the server started (in memory; reset on restart).",
                f"rag_uptime_seconds {time.time() - self.started:.0f}",
            ]
            out += [
                f'rag_requests_total{{path="{p}",status="{s}"}} {n}'
                for (p, s), n in sorted(self.requests.items())
            ]
            out += [f'rag_errors_total{{kind="{k}"}} {n}' for k, n in sorted(self.errors.items())]
            out += [
                f'rag_answers_total{{finish_reason="{k}"}} {n}'
                for k, n in sorted(self.answers.items())
            ]
            out += [
                f'rag_ratings_total{{rating="{k}"}} {n}' for k, n in sorted(self.ratings.items())
            ]
            out += [f'rag_tokens_total{{kind="{k}"}} {n}' for k, n in sorted(self.tokens.items())]
            out += [
                f'rag_stage_seconds_sum{{stage="{s}"}} {self.stage_ms[s] / 1000:.3f}'
                for s in STAGES
            ]
            out.append(f"rag_stage_seconds_count {sum(self.answers.values())}")
            recent = sorted(self.recent)
            for q in (0.5, 0.95):
                if recent:
                    out.append(
                        f'rag_answer_seconds{{quantile="{q}",last="{len(recent)}"}} '
                        f"{recent[min(len(recent) - 1, int(q * len(recent)))] / 1000:.3f}"
                    )
            out += [f"rag_{k} {v}" for k, v in gauges.items()]
        return "\n".join(out) + "\n"


def explain(e):
    reason = getattr(e, "reason", None)
    unavailable = isinstance(e, ModelServerUnavailable)
    if (
        isinstance(e, (TimeoutError, socket.timeout))
        or isinstance(reason, (TimeoutError, socket.timeout))
        or (unavailable and e.kind == "timeout")
    ):
        return (
            504,
            "llm_timeout",
            (
                "the language model did not answer within the time limit "
                "(ROBODOCS_MODELS_LLM_DEADLINE_S, or RAG_THINKING_TIMEOUT_S with thinking on); try again later"
            ),
        )
    if isinstance(e, ModelServerResponseError) or (unavailable and e.kind == "status"):
        return (
            502,
            "llm_error",
            "the language model server returned an error; the administrator should check its log",
        )
    if unavailable or isinstance(e, (urllib.error.URLError, ConnectionError)):
        return (
            503,
            "llm_down",
            (
                "the language model server is not reachable (not started or restarting); "
                "try again in a few minutes. Status: GET /health"
            ),
        )
    if isinstance(e, (sqlite3.Error, ApiException, ResponseHandlingException)):
        return (
            503,
            "index_error",
            (
                "the search index could not be read (being rebuilt or damaged); "
                "try again later. Status: GET /health"
            ),
        )
    return (
        500,
        "internal",
        "internal error while answering; the administrator can find it in logs/app.log",
    )
