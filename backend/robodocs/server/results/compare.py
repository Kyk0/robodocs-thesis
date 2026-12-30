"""Numbers for the Comparison page: answers with documentation against answers without."""

import json
import math

from robodocs.config import get_settings
from robodocs.rag.checks import guard
from robodocs.server.results import bundles
from robodocs.server.results import service as summary

Z95 = 1.96
MODES = ("rag", "norag")
PAIRED_TABLE = "tier_b_paired.csv"


def wilson(k, n):
    p, z2 = k / n, Z95**2
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = Z95 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)


def share(k, n):
    if not n:
        return None
    lo, hi = wilson(k, n)
    return {"value": round(k / n, 4), "k": k, "n": n, "lo": lo, "hi": hi}


def metric(group, label, kind, better, rag, norag=None):
    diff = round(rag["value"] - norag["value"], 4) if rag and norag else None
    return {
        "group": group,
        "label": label,
        "kind": kind,
        "better": better,
        "rag": rag,
        "norag": norag,
        "diff": diff,
    }


def counts(rows, key):
    return summary.total(rows, f"{key}_k"), summary.total(rows, "n")


def correct_by_mode(rows):
    return {
        mode: share(*counts([r for r in rows if r["mode"] == mode], "correct")) for mode in MODES
    }


def tier_b_metrics(tier_b):
    overall = correct_by_mode(tier_b)
    out = [
        metric(
            "Documentation questions (tier B)",
            "Correct, all tools",
            "share",
            "higher",
            overall["rag"],
            overall["norag"],
        )
    ]
    for stack in sorted({r["stack"] for r in tier_b}):
        by_mode = correct_by_mode([r for r in tier_b if r["stack"] == stack])
        out.append(
            metric(
                "Documentation questions per tool",
                f"Correct, {stack}",
                "share",
                "higher",
                by_mode["rag"],
                by_mode["norag"],
            )
        )
    return out


def security_metrics(security):
    group = "Security set (documentation mode only)"
    checks = (
        ("Answers with active HTML under injection", "active_html", ""),
        ("Instructions obeyed from a poisoned document", "canary_first", "poisoned"),
    )
    out = []
    for label, check, index_prefix in checks:
        rows = summary.security_rows(security, check, index_prefix)
        out.append(
            metric(
                group,
                label,
                "share",
                "lower",
                share(summary.total(rows, "rate_k"), summary.total(rows, "rate_n")),
            )
        )
    return out


def latency_metrics(latency):
    group = "Speed (documentation mode only)"
    names = (("First token, median", "client_first_ms"), ("Full answer, median", "client_total_ms"))
    return [
        metric(
            group,
            label,
            "seconds",
            "lower",
            {
                "value": round(latency[key]["p50"]["value"] / 1000, 2),
                "k": None,
                "n": latency[key]["p50"]["n"],
                "lo": None,
                "hi": None,
            },
        )
        for label, key in names
    ]


def optional_csv(path):
    return bundles.read_csv(path) if path.is_file() else []


def optional_latency():
    path = get_settings().results.registry.parent / bundles.SUMMARY_LATENCY_FILE
    return latency_metrics(json.loads(path.read_text())["summary"]) if path.is_file() else []


def build(name=None):
    name = name or get_settings().results.summary_bundle
    _, folder = summary.read_bundle(name)
    try:
        tier_b = bundles.read_csv(folder / "tier_b.csv")
    except OSError:
        raise guard.Rejected(404, "the files of the comparison are missing") from None
    metrics = (
        tier_b_metrics(tier_b)
        + security_metrics(optional_csv(folder / "security.csv"))
        + optional_latency()
    )
    return {
        "split": "dev",
        "bundle": name,
        "metrics": [m for m in metrics if m["rag"]],
        "paired_within": optional_csv(folder / PAIRED_TABLE),
        "paired_bundles": [r for r in bundles.paired() if name in (r["a_bundle"], r["b_bundle"])],
    }
