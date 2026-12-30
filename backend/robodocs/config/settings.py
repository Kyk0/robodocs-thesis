"""Settings: every group together, loaded once from the environment."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError,
)

from robodocs.config.base import ENV_FILE, SettingsError, SettingsGroup
from robodocs.config.data import IndexingSettings, PathSettings, ResultsSettings, StorageSettings
from robodocs.config.models import (
    GenerationSettings,
    LlmSettings,
    ModelSettings,
    SafetySettings,
)
from robodocs.config.rag import RagSettings
from robodocs.config.server import AuthSettings, LimitSettings, LoggingSettings, ServerSettings

GROUPS: dict[str, type[SettingsGroup]] = {
    "paths": PathSettings,
    "storage": StorageSettings,
    "llm": LlmSettings,
    "generation": GenerationSettings,
    "models": ModelSettings,
    "safety": SafetySettings,
    "server": ServerSettings,
    "limits": LimitSettings,
    "auth": AuthSettings,
    "logging": LoggingSettings,
    "rag": RagSettings,
    "indexing": IndexingSettings,
    "results": ResultsSettings,
}


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    paths: PathSettings
    storage: StorageSettings
    llm: LlmSettings
    generation: GenerationSettings
    models: ModelSettings
    safety: SafetySettings
    server: ServerSettings
    limits: LimitSettings
    auth: AuthSettings
    logging: LoggingSettings
    rag: RagSettings
    indexing: IndexingSettings
    results: ResultsSettings

    @classmethod
    def load(cls, env_file: Path | None = ENV_FILE, **groups: dict[str, Any]) -> Settings:
        unknown = set(groups) - set(GROUPS)
        if unknown:
            raise ValueError(f"unknown settings group(s): {', '.join(sorted(unknown))}")
        built, problems = {}, []
        for name, group in GROUPS.items():
            values = group.by_input_name(groups.get(name, {}), group_name=name)
            try:
                built[name] = group(_env_file=env_file, **values)
            except ValidationError as error:
                problems += _explain(group, error)
        if problems:
            raise SettingsError("invalid settings:\n  " + "\n  ".join(problems))
        return cls.model_validate(built)

    def overridden(self) -> list[str]:
        return sorted(name for group in self._groups() for name in group.overridden())

    def _groups(self) -> list[SettingsGroup]:
        return [getattr(self, name) for name in GROUPS]


def _explain(group: type[SettingsGroup], error: ValidationError) -> list[str]:
    lines = []
    for problem in error.errors(include_url=False, include_input=False):
        loc = str(problem["loc"][0]) if problem["loc"] else ""
        if loc in group.model_fields:
            where = group.env_name(loc)
        elif loc in group.env_names():
            where = loc
        else:
            where = group.__name__
        lines.append(f"{where}: {problem['msg']}")
    return lines


_active: Settings | None = None


@lru_cache(maxsize=1)
def _from_environment() -> Settings:
    return Settings.load()


def get_settings() -> Settings:
    return _active or _from_environment()


def use_settings(settings: Settings | None) -> None:
    global _active
    _active = settings
    _from_environment.cache_clear()


def env_names() -> dict[str, str]:
    return {
        group.env_name(field): f"{name}.{field}"
        for name, group in GROUPS.items()
        for field in group.model_fields
    }
