"""Result bundles: the folders of evaluation tables that the Results page lists."""

import csv
import json

from robodocs.config import get_settings
from robodocs.rag.checks import guard

MANIFEST_FIELDS = (
    "bundle",
    "model",
    "config",
    "started",
    "commit",
    "check_version",
    "prompt",
    "thinking",
    "model_weights",
    "top_k",
    "refusal_threshold",
    "rerank_model",
    "embed_model",
    "index",
)
SAMPLING_FIELDS = ("temperature", "max_tokens", "seed")
PAIRED_FILE = "paired_comparison_v2.csv"
SUMMARY_LATENCY_FILE = "latency_prefreeze_20261125/stream_20261125-035453.json"


def read_csv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def listed():
    if not get_settings().results.registry.is_file():
        return []
    rows = [r for r in read_csv(get_settings().results.registry) if r.get("split") == "dev"]
    return sorted(rows, key=lambda r: (r["date"], r["bundle"]), reverse=True)


def paired():
    path = get_settings().results.registry.parent / PAIRED_FILE
    if not path.is_file():
        return []
    names = {r["bundle"] for r in listed()}
    return [r for r in read_csv(path) if r["a_bundle"] in names and r["b_bundle"] in names]


def tables_folder(folder):
    return folder / "v2" / "tables" if (folder / "v2" / "tables").is_dir() else folder / "tables"


def detail(name):
    if name not in {r["bundle"] for r in listed()}:
        raise guard.Rejected(404, "unknown bundle")
    folder = get_settings().results.registry.parent / "bundles" / name
    try:
        manifest = json.loads((folder / "manifest.json").read_text())
        tables = {p.stem: read_csv(p) for p in sorted(tables_folder(folder).glob("*.csv"))}
    except OSError:
        raise guard.Rejected(404, "the files of this bundle are missing") from None
    return {
        "bundle": name,
        "split": "dev",
        "manifest": {
            **{k: manifest.get(k) for k in MANIFEST_FIELDS},
            "sampling": {k: manifest.get("sampling_sent", {}).get(k) for k in SAMPLING_FIELDS},
        },
        "tables": tables,
    }
