"""Numbers for the Metrics page, read from the request log and the query log."""

import collections
import functools
import json
import time
from datetime import datetime

from robodocs import logs as obs
from robodocs.config import get_settings
from robodocs.indexing.sources.catalogue import load_stacks
from robodocs.rag.checks import guard

WINDOWS = {"1h": 3600, "24h": 86400, "7d": 7 * 86400}
DEFAULT_WINDOW = "24h"
TS_FORMAT = "%Y-%m-%dT%H:%M:%S%z"
QUESTION_PATHS = ("/api/ask", "/api/ask/stream")
RATINGS = ("useful", "not_useful")
GUARD_KINDS = {
    400: "bad_input",
    401: "access_code",
    403: "forbidden",
    413: "too_large",
    429: "rate_limit",
}
BUSY_MARK = "server busy"
ASLEEP_MARK = "language model is not running"
TOP_STACKS = 10


@functools.cache
def _known_labels():
    stacks = load_stacks()
    return sorted((*stacks.labels(), *stacks.aliases), key=len, reverse=True), stacks.aliases


def parse_line(line):
    if not line.startswith("{"):
        return None
    try:
        row = json.loads(line)
        row["at"] = datetime.strptime(row["ts"], TS_FORMAT).timestamp()
    except (ValueError, KeyError, TypeError):
        return None
    return row


def read_log(path, since, until):
    rows, oldest = [], None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for row in filter(None, map(parse_line, f)):
                oldest = row["at"] if oldest is None else min(oldest, row["at"])
                if since <= row["at"] <= until:
                    rows.append(row)
    except OSError:
        pass
    return rows, oldest


def quantile(sorted_values, q):
    return sorted_values[min(len(sorted_values) - 1, int(q * len(sorted_values)))]


def latency(answers):
    out = {}
    for stage in obs.STAGES:
        values = sorted(
            v
            for a in answers
            if isinstance(v := (a.get("stage_ms") or {}).get(stage), (int, float)) and v > 0
        )
        out[stage] = {
            "n": len(values),
            "p50": round(quantile(values, 0.5)) if values else None,
            "p95": round(quantile(values, 0.95)) if values else None,
        }
    return out


def stack_labels(stack):
    labels = []
    known_labels, aliases = _known_labels()
    for part in str(stack or "").split(" + "):
        known = next((k for k in known_labels if part.strip().lower().startswith(k.lower())), None)
        if part.strip():
            labels.append(aliases.get(known, known) if known else "other")
    return labels


def guard_kind(row):
    if row.get("status") == 503 and str(row.get("error", "")).startswith(BUSY_MARK):
        return "busy"
    return GUARD_KINDS.get(row.get("status"))


def last_ratings(rows):
    last = {}
    for r in sorted(rows, key=lambda r: r["at"]):
        if r.get("rating") in RATINGS and r.get("answer_id") and r.get("status", 200) == 200:
            last[r["answer_id"]] = r["rating"]
    counts = collections.Counter(last.values())
    return {rating: counts[rating] for rating in RATINGS}


def iso(at):
    return None if at is None else time.strftime(TS_FORMAT, time.localtime(at))


def by_count(counter):
    return dict(sorted(counter.items(), key=lambda item: (-item[1], item[0])))


def snapshot(window=DEFAULT_WINDOW, now=None, request_log=None, query_log=None):
    if window not in WINDOWS:
        raise guard.Rejected(400, f"'window' must be one of: {', '.join(WINDOWS)}")
    now = time.time() if now is None else now
    since = now - WINDOWS[window]
    request_rows, requests_from = read_log(
        request_log or get_settings().logging.request_log, since, now
    )
    query_rows, answers_from = read_log(query_log or get_settings().logging.query_log, since, now)
    requests = [r for r in request_rows if r.get("event") == "request"]
    answers = list(
        {
            r["answer_id"]: r
            for r in requests + query_rows
            if r.get("finish_reason") and r.get("answer_id")
        }.values()
    )

    finish = collections.Counter(a["finish_reason"] for a in answers)
    guards = collections.Counter(filter(None, map(guard_kind, requests)))
    kinds = collections.Counter(r["error_kind"] for r in requests if r.get("error_kind"))
    client_gone = kinds.pop("client_gone", 0)
    stacks = collections.Counter(label for a in answers for label in stack_labels(a.get("stack")))
    return {
        "window": window,
        "from": iso(since),
        "to": iso(now),
        "log_from": {"requests": iso(requests_from), "answers": iso(answers_from)},
        "requests": {
            "total": len(requests),
            "questions": sum(r.get("path") in QUESTION_PATHS for r in requests),
            "by_path": by_count(
                collections.Counter(
                    r.get("path") if r.get("path") in obs.KNOWN_PATHS else "other" for r in requests
                )
            ),
        },
        "answers": {
            "total": len(answers),
            "refused": finish["refused"],
            "small_talk": finish["small_talk"],
            "by_finish_reason": by_count(finish),
        },
        "latency_ms": latency(answers),
        "guard": {"total": sum(guards.values()), "by_kind": by_count(guards)},
        "llm_asleep": sum(
            r.get("status") == 503 and ASLEEP_MARK in str(r.get("error", "")) for r in requests
        ),
        "errors": {"total": sum(kinds.values()), "by_kind": by_count(kinds)},
        "client_gone": client_gone,
        "stacks": [
            {"stack": s, "answers": n} for s, n in list(by_count(stacks).items())[:TOP_STACKS]
        ],
        "ratings": last_ratings(requests + query_rows),
    }


def _label(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def prometheus(snap):
    w = f'window="{snap["window"]}"'
    out = [
        f"# From the logs, last {snap['window']} (observability/metrics.py).",
        f"rag_window_requests{{{w}}} {snap['requests']['total']}",
        f"rag_window_questions{{{w}}} {snap['requests']['questions']}",
        f"rag_window_llm_asleep{{{w}}} {snap['llm_asleep']}",
        f"rag_window_client_gone{{{w}}} {snap['client_gone']}",
    ]
    for name, label, counts in (
        ("answers", "finish_reason", snap["answers"]["by_finish_reason"]),
        ("guard_hits", "kind", snap["guard"]["by_kind"]),
        ("errors", "kind", snap["errors"]["by_kind"]),
        ("ratings", "rating", snap["ratings"]),
        ("stack_answers", "stack", {s["stack"]: s["answers"] for s in snap["stacks"]}),
    ):
        out += [
            f'rag_window_{name}{{{w},{label}="{_label(k)}"}} {n}' for k, n in sorted(counts.items())
        ]
    for stage, t in snap["latency_ms"].items():
        out += [
            f'rag_window_stage_seconds{{{w},stage="{stage}",quantile="{q}"}} {t[key] / 1000:.3f}'
            for q, key in (("0.5", "p50"), ("0.95", "p95"))
            if t[key] is not None
        ]
    return "\n".join(out) + "\n"
