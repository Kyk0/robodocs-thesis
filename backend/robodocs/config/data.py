"""Settings of the data on disk: paths, the Qdrant store, index building, result files."""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from pydantic import (
    Field,
    SecretStr,
)

from robodocs.config.base import PROJECT_ROOT, HttpUrl, SettingsGroup, UserPath


class PathSettings(SettingsGroup):
    data: UserPath = PROJECT_ROOT / "data"
    app_db: str = Field("data/app.db", validation_alias="APP_DB_PATH")
    database_url: str | None = Field(None, validation_alias="ROBODOCS_DATABASE_URL")

    root: ClassVar[Path] = PROJECT_ROOT

    @property
    def accounts_url(self) -> str:
        return self.database_url or f"sqlite:///{self.app_db}"

    @property
    def raw(self) -> Path:
        return self.data / "raw"

    @property
    def qdrant_local(self) -> Path:
        return self.data / "qdrant"

    @property
    def index_info(self) -> Path:
        return self.data / "index_info.json"

    @property
    def results(self) -> Path:
        return self.root / "results"

    @property
    def questions(self) -> Path:
        return self.root / "questions_v0.jsonl"

    @property
    def examples_file(self) -> Path:
        return Path(__file__).resolve().parents[1] / "server" / "site" / "examples.json"


class StorageSettings(SettingsGroup):
    qdrant_url: HttpUrl | None = None
    qdrant_api_key: SecretStr = SecretStr("")
    collection: str = "robodocs_chunks"


class IndexingSettings(SettingsGroup):
    max_chunk_chars: int = Field(1800, ge=200)


class ResultsSettings(SettingsGroup):
    registry: UserPath = Field(PROJECT_ROOT / "results" / "registry_v2.csv")
    summary_bundle: str = Field("2026-11-25_qwen3.5-9b_candidate")
