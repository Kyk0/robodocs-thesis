"""Typed settings read from the environment and .env."""

from robodocs.config.base import PROJECT_ROOT, SettingsError
from robodocs.config.models import GenerationSettings
from robodocs.config.rag import RagSettings
from robodocs.config.settings import Settings, env_names, get_settings, use_settings

__all__ = [
    "PROJECT_ROOT",
    "GenerationSettings",
    "RagSettings",
    "Settings",
    "SettingsError",
    "env_names",
    "get_settings",
    "use_settings",
]
