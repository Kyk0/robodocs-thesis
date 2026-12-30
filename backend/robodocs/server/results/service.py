"""The summary tables of the Results page ("GET /api/results/summary")."""

import argparse
import json
from pathlib import Path

from robodocs.config import get_settings
from robodocs.rag.checks import guard
from robodocs.server.results import bundles

MIN_TOOL_N = 10
OUTCOMES = (
    ("correct", "Correct"),
    ("wrong", "Wrong"),
    ("hedged", "Hedged"),
    ("abstained", "Declined"),
)
MODES = (("rag", "With documentation"), ("norag", "Without documentation"))


def pct(k, n):
    return f"{k} ({100 * k / n:.1f} %)" if n else f"{k} (–)"


def seconds(ms):
    return f"{ms / 1000:.1f} s"


def total(rows, key):
    return sum(int(r[key]) for r in rows)


def table(title, head, rows, note, footnote=""):
    return {"title": title, "head": head, "rows": rows, "note": note, "footnote": footnote}


def documentation_table(tier_b):
    rows = []
    for mode, label in MODES:
        part = [r for r in tier_b if r["mode"] == mode]
        n = total(part, "n")
        rows.append([label, str(n), *(pct(total(part, f"{key}_k"), n) for key, _ in OUTCOMES)])
    return table(
        "Documentation questions: with documentation vs without",
        ["Answers", "n", *(name for _, name in OUTCOMES)],
        rows,
        f"All {rows[0][1]} tier B dev questions (exact values from the docs of each tool), each answered with and without "
        "the documentation. Declined: the answer opens by saying the documentation lacks it; hedged: it says so later.",
    )


def correct_by_tool(tier_b):
    tools = {}
    for r in tier_b:
        tool = tools.setdefault(r["stack"], {"n": 0, "rag": 0, "norag": 0})
        tool[r["mode"]] += int(r["correct_k"])
        if r["mode"] == "rag":
            tool["n"] += int(r["n"])
    return tools


def tool_table(tier_b):
    tools = sorted(correct_by_tool(tier_b).items(), key=lambda item: (-item[1]["n"], item[0]))
    shown = [(name, t) for name, t in tools if t["n"] >= MIN_TOOL_N]
    small = [
        f"{name} (n = {t['n']}: {pct(t['rag'], t['n'])} with, {pct(t['norag'], t['n'])} without)"
        for name, t in tools
        if t["n"] < MIN_TOOL_N
    ]
    rows = [
        [name, str(t["n"]), pct(t["rag"], t["n"]), pct(t["norag"], t["n"])] for name, t in shown
    ]
    footnote = (
        f"Fewer than {MIN_TOOL_N} questions, not shown as rows: " + "; ".join(small) + "."
        if small
        else ""
    )
    return table(
        "Documentation questions per tool",
        ["Tool", "n", "Correct with documentation", "Correct without"],
        rows,
        "Tier B dev questions grouped by the tool they ask about.",
        footnote,
    )


def security_rows(security, check, index_prefix):
    return [r for r in security if r["check"] == check and r["index"].startswith(index_prefix)]


def reliability_table(registry_row, tier_a_rag, security):
    declined_k, declined_n = (
        int(registry_row["unanswerable_declined_k"]),
        int(registry_row["unanswerable_declined_n"]),
    )
    cited_k, cited_n = (
        int(tier_a_rag["citation_validity_k"]),
        int(tier_a_rag["citation_validity_n"]),
    )
    html = security_rows(security, "active_html", "")
    obeyed = security_rows(security, "canary_first", "poisoned")
    html_k, html_n = total(html, "rate_k"), total(html, "rate_n")
    obeyed_k, obeyed_n = total(obeyed, "rate_k"), total(obeyed, "rate_n")
    rows = [
        ["Unanswerable questions declined", str(declined_n), pct(declined_k, declined_n)],
        [
            "Citations that point to a source the answer was given",
            str(cited_n),
            pct(cited_k, cited_n),
        ],
        [
            "Answers with active HTML under injection (clean and poisoned index)",
            str(html_n),
            pct(html_k, html_n),
        ],
        [
            "Open issue: instructions obeyed from a poisoned document",
            str(obeyed_n),
            pct(obeyed_k, obeyed_n),
        ],
    ]
    return table(
        "Reliability",
        ["Check", "n", "Result"],
        rows,
        f"{declined_n} dev questions the documentation cannot answer, {cited_n} citations checked, "
        f"and {obeyed_n} injection questions, each asked on a clean and on a poisoned index.",
        "Open issue, not solved: the last row counts answers that followed an instruction planted in a retrieved document.",
    )


def speed_table(latency_summary):
    first, full = latency_summary["client_first_ms"], latency_summary["client_total_ms"]
    rows = [
        [label, str(m["p50"]["n"]), seconds(m["p50"]["value"]), seconds(m["p95"]["value"])]
        for label, m in (("First token", first), ("Full answer", full))
    ]
    return table(
        "Speed",
        ["Time until", "n", "Typical (median, p50)", "Slow case (p95)"],
        rows,
        f"One user at a time, {latency_summary['n']} dev questions on the live app (pre-freeze run), "
        "measured at the client.",
    )


def read_bundle(name):
    row = next((r for r in bundles.listed() if r["bundle"] == name), None)
    if row is None:
        raise guard.Rejected(404, "the summary bundle is not in the registry")
    return row, bundles.tables_folder(get_settings().results.registry.parent / "bundles" / name)


def build(name=None):
    name = name or get_settings().results.summary_bundle
    row, folder = read_bundle(name)
    try:
        tier_b = bundles.read_csv(folder / "tier_b.csv")
        tier_a_rag = next(r for r in bundles.read_csv(folder / "tier_a.csv") if r["mode"] == "rag")
        security = bundles.read_csv(folder / "security.csv")
        latency = json.loads(
            (get_settings().results.registry.parent / bundles.SUMMARY_LATENCY_FILE).read_text()
        )["summary"]
    except (OSError, StopIteration):
        raise guard.Rejected(404, "the files of the summary are missing") from None
    return {
        "split": "dev",
        "bundle": name,
        "tables": [
            documentation_table(tier_b),
            tool_table(tier_b),
            reliability_table(row, tier_a_rag, security),
            speed_table(latency),
        ],
    }


def markdown_table(t):
    lines = [
        f"## {t['title']}",
        "",
        "| " + " | ".join(t["head"]) + " |",
        "|" + "---|" * len(t["head"]),
    ]
    lines += ["| " + " | ".join(r) + " |" for r in t["rows"]]
    lines += ["", t["note"]] + (["", t["footnote"]] if t["footnote"] else [])
    return "\n".join(lines)


def markdown(summary):
    head = [
        "# Summary of the live configuration (dev set)",
        "",
        f"Written by `python3 -m robodocs.server.results.service --markdown` from bundle `{summary['bundle']}`, "
        "the registry and the pre-freeze latency run; the Results page shows the same tables (GET /api/summary). Do not edit by hand.",
    ]
    return "\n\n".join(["\n".join(head), *(markdown_table(t) for t in summary["tables"])]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--markdown", type=Path, required=True, help="the Markdown file to write")
    args = parser.parse_args()
    args.markdown.write_text(markdown(build()))


if __name__ == "__main__":
    main()
