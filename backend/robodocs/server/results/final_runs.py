"""The four final runs of the thesis; every number is counted from final/outcomes.csv."""

import csv
import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from robodocs.server.results.stats.significance import mean_ci, proportion

FOLDER = Path(__file__).parent / "final"
SPLIT = "test"
MODES = ("rag", "norag")
MEASURES = {
    "facts_rag_correct": ("fact", "rag"),
    "facts_norag_correct": ("fact", "norag"),
    "no_answer_rag_declined": ("refuse", "rag"),
    "no_answer_norag_declined": ("refuse", "norag"),
}
MEASURE_LABELS = {
    "facts_rag_correct": "Exact facts, with documentation",
    "facts_norag_correct": "Exact facts, from memory",
    "no_answer_rag_declined": "No answer exists, declined, with documentation",
    "no_answer_norag_declined": "No answer exists, declined, from memory",
}


@lru_cache(maxsize=1)
def runs():
    return json.loads((FOLDER / "runs.json").read_text())


@lru_cache(maxsize=1)
def outcomes():
    with (FOLDER / "outcomes.csv").open(newline="") as f:
        return list(csv.DictReader(f))


def results(name, measure):
    kind, mode = MEASURES[measure]
    column = f"{name}|{mode}"
    return {
        (r["set"], r["id"]): int(r[column])
        for r in outcomes()
        if r["kind"] == kind and r.get(column)
    }


def share(prefix, values):
    p = proportion(sum(values), len(values))
    return {
        f"{prefix}_k": p.successes,
        f"{prefix}_n": p.n,
        prefix: round(p.value, 4),
        f"{prefix}_lo": round(p.interval.low, 4),
        f"{prefix}_hi": round(p.interval.high, 4),
    }


@lru_cache(maxsize=1)
def listed():
    rows = []
    for run in runs():
        row = dict(run["identity"])
        for measure in MEASURES:
            values = results(row["bundle"], measure)
            if values:
                row |= share(measure, list(values.values()))
        rows.append(row)
    return rows


def compare(a, b, measure):
    first, second = results(a, measure), results(b, measure)
    shared = sorted(first.keys() & second.keys())
    if not shared:
        return None
    x, y = [first[key] for key in shared], [second[key] for key in shared]
    difference = mean_ci([after - before for before, after in zip(x, y)])
    low, high = difference.interval.low, difference.interval.high
    verdict = "B higher" if low > 0 else "B lower" if high < 0 else "no significant difference"
    return {
        "a_bundle": a,
        "b_bundle": b,
        "measure": MEASURE_LABELS[measure],
        "n": len(shared),
        "k_a": sum(x),
        "k_b": sum(y),
        "mean_a": round(sum(x) / len(x), 4),
        "mean_b": round(sum(y) / len(y), 4),
        "diff_b_minus_a": round(difference.value, 4),
        "lo": round(low, 4),
        "hi": round(high, 4),
        "verdict": verdict,
        "a_only": sum(1 for p, q in zip(x, y) if p > q),
        "b_only": sum(1 for p, q in zip(x, y) if q > p),
    }


@lru_cache(maxsize=1)
def paired():
    names = [run["identity"]["bundle"] for run in runs()]
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1 :]]
    rows = [compare(a, b, measure) for a, b in pairs for measure in MEASURES]
    return [row for row in rows if row]


def tables(name):
    groups = defaultdict(list)
    for r in outcomes():
        for mode in MODES:
            if r["kind"] == "fact" and r.get(f"{name}|{mode}"):
                groups[r["library"], r["type"], mode].append(int(r[f"{name}|{mode}"]))
    return {
        "tier_b": [
            {
                "stack": library,
                "type": kind,
                "mode": mode,
                "n": len(values),
                **share("correct", values),
            }
            for (library, kind, mode), values in sorted(groups.items())
        ]
    }


def detail(name):
    run = next((r for r in runs() if r["identity"]["bundle"] == name), None)
    if run is None:
        return None
    return {"bundle": name, "split": SPLIT, "manifest": run["manifest"], "tables": tables(name)}
