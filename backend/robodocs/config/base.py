"""Building blocks of the settings: the project root, value types and the SettingsGroup base."""

from __future__ import annotations

import ipaddress
from pathlib import Path
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BeforeValidator,
    Field,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


ENV_FILE = PROJECT_ROOT / ".env"


ENV_PREFIX = "RAG_"


HttpUrl = Annotated[str, Field(pattern=r"^https?://\S+$")]


def _split_commas(value: Any) -> Any:
    if isinstance(value, str):
        return tuple(dict.fromkeys(part.strip() for part in value.split(",") if part.strip()))
    return value


CommaList = Annotated[tuple[str, ...], NoDecode, BeforeValidator(_split_commas)]


UserPath = Annotated[Path, AfterValidator(Path.expanduser)]


class SettingsError(ValueError):
    pass


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class SettingsGroup(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
        validate_default=True,
    )

    @classmethod
    def env_name(cls, field: str) -> str:
        alias = cls.model_fields[field].validation_alias
        return alias if isinstance(alias, str) else cls.model_config["env_prefix"] + field.upper()

    @classmethod
    def by_input_name(cls, values: dict[str, Any], group_name: str = "") -> dict[str, Any]:
        out = {}
        for field, value in values.items():
            if field not in cls.model_fields:
                raise ValueError(
                    f"settings group {group_name or cls.__name__!r} has no field {field!r}; "
                    f"fields: {', '.join(cls.model_fields)}"
                )
            alias = cls.model_fields[field].validation_alias
            out[alias if isinstance(alias, str) else field] = value
        return out

    @classmethod
    def env_names(cls) -> list[str]:
        return [cls.env_name(field) for field in cls.model_fields]

    def overridden(self) -> list[str]:
        return sorted(self.env_name(name) for name in self.model_fields_set)
