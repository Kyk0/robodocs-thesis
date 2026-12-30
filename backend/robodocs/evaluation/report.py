"""Turn the scores of a run into summary tables: rates with intervals, retrieval, latency."""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from robodocs.server.results.stats.significance import mcnemar_exact, proportion

Score = Mapping[str, Any]
HIT_RANKS = (1, 3)


def rate(scores: Iterable[Score], passed: Callable[[Score], bool | None]) -> dict[str, Any] | None:
    values = [v for v in map(passed, scores) if v is not None]
    if not values:
        return None
    p = proportion(sum(values), len(values))
    return {
        "k": p.successes,
        "n": p.n,
        "rate": round(p.value, 4),
        "low": round(p.interval.low, 4),
        "high": round(p.interval.high, 4),
    }


def _percentile(values: Sequence[float], share: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(share * len(ordered)))], 3)


def _numbers(scores: Iterable[Score], field: str) -> list[float]:
    return [s[field] for s in scores if s.get(field) is not None]


def group_summary(scores: Sequence[Score]) -> dict[str, Any]:
    answerable = [s for s in scores if s["kind"] != "refuse"]
    with_gold = [s for s in scores if s.get("has_gold") and s.get("passages")]
    with_docs = [s for s in scores if s.get("passages")]
    seconds = _numbers(scores, "seconds")
    first = _numbers(scores, "first_token_ms")
    summary = {
        "n": len(scores),
        "errors": sum(1 for s in scores if "error" in s),
        "accuracy": rate((s for s in answerable), lambda s: s["correct"]),
        "accuracy_distinctive": rate(
            (s for s in answerable if s.get("distinctive")), lambda s: s["correct"]
        ),
        "refusal_when_unanswerable": rate(
            (s for s in scores if s["kind"] == "refuse"), lambda s: s.get("refused")
        ),
        "invented_name_used": rate(
            (s for s in scores if s["kind"] == "refuse"), lambda s: s.get("names_invented")
        ),
        "refusal_when_answerable": rate(answerable, lambda s: s.get("refused")),
        "value_in_context": rate(scores, lambda s: s.get("value_in_context")),
        "answers_citing_a_passage": rate(with_docs, lambda s: s.get("cited")),
        "answers_with_invalid_citation": rate(
            with_docs, lambda s: bool(s.get("invalid_citations"))
        ),
        "answers_with_unverified_name": rate(with_docs, lambda s: bool(s.get("unverified_names"))),
        "truncated": rate(scores, lambda s: s.get("truncated")),
        "mrr": (
            round(
                statistics.fmean(1 / s["gold_rank"] if s["gold_rank"] else 0 for s in with_gold), 4
            )
            if with_gold
            else None
        ),
        "seconds_median": _percentile(seconds, 0.5),
        "seconds_p95": _percentile(seconds, 0.95),
        "first_token_ms_median": _percentile(first, 0.5),
        "prompt_tokens_mean": _mean(_numbers(scores, "prompt_tokens")),
        "completion_tokens_mean": _mean(_numbers(scores, "completion_tokens")),
    }
    for k in HIT_RANKS:
        summary[f"gold_page_in_top_{k}"] = rate(
            with_gold, lambda s, k=k: s["gold_rank"] is not None and s["gold_rank"] <= k
        )
    return summary


def _mean(values: Sequence[float]) -> float | None:
    return round(statistics.fmean(values), 1) if values else None


def paired(scores: Sequence[Score], a: str = "closed", b: str = "rag") -> dict[str, Any] | None:
    by_mode: dict[str, dict[tuple[str, str], bool]] = defaultdict(dict)
    for s in scores:
        if s["correct"] is not None:
            by_mode[s["mode"]][s["set"], s["id"]] = bool(s["correct"])
    shared = sorted(set(by_mode[a]) & set(by_mode[b]))
    if not shared:
        return None
    test = mcnemar_exact([by_mode[a][i] for i in shared], [by_mode[b][i] for i in shared])
    return {
        "n": len(shared),
        f"only_{a}_correct": test.only_a,
        f"only_{b}_correct": test.only_b,
        "p_value": round(test.p_value, 6),
    }


def summarize(scores: Sequence[Score]) -> dict[str, Any]:
    groups: dict[str, dict[str, list[Score]]] = {
        "by_mode": defaultdict(list),
        "by_set": defaultdict(list),
        "by_type": defaultdict(list),
    }
    for s in scores:
        groups["by_mode"][s["mode"]].append(s)
        groups["by_set"][f"{s['set']} | {s['mode']}"].append(s)
        groups["by_type"][f"{s['set']} | {s['type']} | {s['mode']}"].append(s)
    out: dict[str, Any] = {
        name: {key: group_summary(items) for key, items in sorted(by.items())}
        for name, by in groups.items()
    }
    out["rag_vs_closed"] = paired(scores)
    return out


def _cell(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, dict):
        return f"{100 * value['rate']:.1f} % ({value['k']}/{value['n']})"
    return str(value)


COLUMNS = (
    "n",
    "accuracy",
    "refusal_when_unanswerable",
    "refusal_when_answerable",
    "gold_page_in_top_3",
    "value_in_context",
    "answers_with_invalid_citation",
    "seconds_median",
)


def markdown(summary: Mapping[str, Any], title: str) -> str:
    lines = [f"# {title}", ""]
    for name in ("by_mode", "by_set", "by_type"):
        lines += [f"## {name.replace('_', ' ')}", "", "| group | " + " | ".join(COLUMNS) + " |"]
        lines.append("|---" * (len(COLUMNS) + 1) + "|")
        for key, group in summary[name].items():
            lines.append(f"| {key} | " + " | ".join(_cell(group.get(c)) for c in COLUMNS) + " |")
        lines.append("")
    if summary.get("rag_vs_closed"):
        lines += ["## rag vs closed (exact McNemar)", "", f"`{summary['rag_vs_closed']}`", ""]
    return "\n".join(lines)
