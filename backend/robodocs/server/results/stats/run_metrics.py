"""Retrieval scores of one evaluation run: at which rank the expected page was found."""

import re


def page_key(url):
    path = re.sub(r"(\.html)?(#.*)?$", "", url.split("://")[-1])
    key = "/".join(path.split("/")[-2:])
    gh = re.match(r"github\.com/([^/]+/[^/]+)/blob/([0-9a-f]{7})[0-9a-f]*/", path)
    if gh:
        return f"{gh.group(1)}@{gh.group(2)}:{key}"
    distro = re.search(r"docs\.ros\.org/en/([a-z]+)/", url)
    return f"{distro.group(1)}:{key}" if distro else key


def summarize(questions, rows, indexed_keys):
    evaluable = [
        q
        for q in questions
        if q["source"].startswith("http") and page_key(q["source"]) in indexed_keys
    ]
    ranks = [
        rows[q["id"]].get("gold_rank", rows[q["id"]].get("source_rank"))
        for q in evaluable
        if q["id"] in rows
    ]
    agree = [len(set(r["answers"])) == 1 for r in rows.values() if r.get("answers")]
    prompt = [
        r["tokens"].get("prompt_tokens")
        for r in rows.values()
        if r.get("tokens", {}).get("prompt_tokens")
    ]
    source = [
        r["retrieval"]["source_tokens"]
        for r in rows.values()
        if "source_tokens" in r.get("retrieval", {})
    ]
    return {
        "evaluable": len(evaluable),
        "hit1": sum(r == 1 for r in ranks),
        "hit5": sum(r is not None and r <= 5 for r in ranks),
        "mrr": round(sum(1 / r for r in ranks if r) / max(1, len(ranks)), 3),
        "avg_prompt_tokens": round(sum(prompt) / len(prompt)) if prompt else None,
        "avg_source_tokens": round(sum(source) / len(source)) if source else None,
        "mean_rank_found": round(
            sum(r for r in ranks if r) / max(1, sum(1 for r in ranks if r)), 2
        ),
        "missed": [
            q["id"]
            for q in evaluable
            if q["id"] in rows
            and rows[q["id"]].get("gold_rank", rows[q["id"]].get("source_rank")) is None
        ],
        "repeats": max((len(r.get("answers", [])) for r in rows.values()), default=0),
        "agree_all": sum(agree),
        "answered": len(agree),
    }
