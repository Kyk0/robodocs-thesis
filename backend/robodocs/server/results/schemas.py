"""Replies of the Results and Comparison pages."""

from typing import Any

from robodocs.server.common.schemas import OpenReply


class StepComparison(OpenReply):
    steps: list[str]
    settings: dict[str, dict[str, Any]]
    summary: dict[str, dict[str, Any]]
    files: dict[str, str]
    gold_indexed: dict[str, bool]
    eval_file: str | None
    rows: list[dict[str, Any]]


class BundleList(OpenReply):
    split: str
    bundles: list[dict[str, Any]]


class PairedRows(OpenReply):
    split: str
    rows: list[dict[str, Any]]


class Bundle(OpenReply):
    bundle: str
    split: str
    manifest: dict[str, Any]
    tables: Any


class ResultsSummary(OpenReply):
    split: str
    bundle: str
    tables: list[dict[str, Any]]


class ModesComparison(OpenReply):
    split: str
    bundle: str
    metrics: list[dict[str, Any]]
    paired_within: list[dict[str, Any]]
    paired_bundles: list[dict[str, Any]]
