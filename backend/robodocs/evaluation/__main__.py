"""Command line of the evaluation: "python -m robodocs.evaluation run|score|audit"."""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path
from typing import Any

from robodocs.config import Settings, use_settings
from robodocs.evaluation import questions as question_files
from robodocs.evaluation import report, runner, scoring
from robodocs.evaluation.questions import Question
from robodocs.rag.build import build_pipeline

SCORES = "scores.jsonl"
SUMMARY = "summary.json"
AUDIT_COLUMNS = ("id", "mode", "type", "question", "expected", "answer", "auto", "human", "note")


def parse_overrides(pairs: list[str]) -> dict[str, dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}
    for pair in pairs:
        name, _, value = pair.partition("=")
        group, _, field = name.partition(".")
        if not (group and field and _):
            raise SystemExit(f"--set needs group.field=value, got {pair!r}")
        groups.setdefault(group, {})[field] = value
    return groups


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def run(args: argparse.Namespace) -> None:
    overrides = parse_overrides(args.set)
    settings = Settings.load(**overrides)
    use_settings(settings)
    folder = settings.paths.results / args.name
    questions = question_files.load_all(args.questions)[: args.limit]
    pipeline = build_pipeline(settings)
    try:
        runner.write_manifest(folder, pipeline, settings, args.questions, args.modes, overrides)
        if args.thinking:
            manifest = folder / runner.MANIFEST
            manifest.write_text(
                json.dumps({**json.loads(manifest.read_text()), "thinking": True}, indent=2)
            )
        asked = runner.run(pipeline, questions, folder, args.modes, args.workers, args.thinking)
    finally:
        pipeline.close()
    print(f"{asked} answers written to {folder}")


def questions_by_key(manifest: dict[str, Any]) -> dict[tuple[str, str], Question]:
    paths = [Path(p) for p in manifest["questions"]]
    return {(q.set, q.id): q for q in question_files.load_all(paths)}


def score(args: argparse.Namespace) -> None:
    folder = Settings.load().paths.results / args.name
    manifest = json.loads((folder / runner.MANIFEST).read_text())
    questions = questions_by_key(manifest)
    records = read_jsonl(folder / runner.ANSWERS)
    latest = {(r["set"], r["id"], r["mode"]): r for r in records}
    scores = [
        scoring.score(questions[r["set"], r["id"]], r)
        for r in latest.values()
        if (r["set"], r["id"]) in questions
    ]
    (folder / SCORES).write_text("".join(json.dumps(s) + "\n" for s in scores))
    summary = report.summarize(scores)
    (folder / SUMMARY).write_text(json.dumps(summary, indent=2) + "\n")
    (folder / "summary.md").write_text(report.markdown(summary, args.name))
    print(report.markdown({**summary, "by_type": {}}, args.name))


def audit(args: argparse.Namespace) -> None:
    folder = Settings.load().paths.results / args.name
    manifest = json.loads((folder / runner.MANIFEST).read_text())
    questions = questions_by_key(manifest)
    answers = {(r["set"], r["id"], r["mode"]): r for r in read_jsonl(folder / runner.ANSWERS)}
    scores = [s for s in read_jsonl(folder / SCORES) if s["correct"] is not None]
    sample = random.Random(args.seed).sample(scores, min(args.n, len(scores)))
    with (folder / "audit.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(AUDIT_COLUMNS)
        for s in sample:
            q = questions[s["set"], s["id"]]
            expected = "REFUSE" if q.kind == "refuse" else q.answer
            answer = answers[s["set"], s["id"], s["mode"]].get("answer", "")
            auto = "right" if s["correct"] else "wrong"
            writer.writerow([s["id"], s["mode"], s["type"], q.question, expected, answer, auto])
    print(f"{len(sample)} rows written to {folder / 'audit.csv'}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m robodocs.evaluation", description=__doc__)
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("run", help="answer question files and write a run folder")
    p.add_argument("name", help="run name: the folder under results/")
    p.add_argument("questions", nargs="+", type=Path, help="question files (.jsonl)")
    p.add_argument("--modes", nargs="+", choices=("rag", "closed"), default=["rag", "closed"])
    p.add_argument("--set", action="append", default=[], metavar="GROUP.FIELD=VALUE")
    p.add_argument("--limit", type=int, default=None, help="only the first N questions")
    p.add_argument("--workers", type=int, default=8, help="questions answered at once")
    p.add_argument("--thinking", action="store_true", help="answer in the model's thinking mode")
    p.set_defaults(command=run)

    p = commands.add_parser("score", help="score the answers of a run and write the summary")
    p.add_argument("name")
    p.set_defaults(command=score)

    p = commands.add_parser("audit", help="write a sample of scored answers for a manual check")
    p.add_argument("name")
    p.add_argument("--n", type=int, default=50)
    p.add_argument("--seed", type=int, default=0)
    p.set_defaults(command=audit)

    args = parser.parse_args()
    args.command(args)


if __name__ == "__main__":
    main()
