"""Settings of the index build. "RAG_<NAME>" in the environment or .env overrides a default."""

import os
from pathlib import Path

from dotenv import dotenv_values

from robodocs.config.base import ENV_FILE, PROJECT_ROOT

_FILE = dotenv_values(ENV_FILE)


def _env(name: str, default):
    raw = os.environ.get("RAG_" + name) or _FILE.get("RAG_" + name)
    if not raw:
        return default
    if isinstance(default, bool):
        return raw.lower() in ("1", "true", "yes", "on")
    if isinstance(default, Path):
        return Path(raw).expanduser()
    return type(default)(raw)


DATA = _env("DATA", PROJECT_ROOT / "data")
RAW = DATA / "raw"
INDEX_INFO = DATA / "index_info.json"

COLLECTION = _env("COLLECTION", "robodocs_chunks")
LEGACY_COLLECTION = "docs"

EMBED_MODEL = _env("EMBED_MODEL", "Qwen/Qwen3-Embedding-0.6B")
EMBED_REVISION = _env("EMBED_REVISION", "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3")

MAX_CHUNK_CHARS = _env("MAX_CHUNK_CHARS", 1800)
CHUNK_OVERLAP_BLOCKS = _env("CHUNK_OVERLAP_BLOCKS", 0)
HARD_MAX_CHARS = 6000
MIN_CHUNK_CHARS = 40
CPP_UNDOCUMENTED = _env("CPP_UNDOCUMENTED", False)

RELEASE_NOTES = [
    "Releases/Release-*",
    "Releases/Alpha-*",
    "Releases/Beta*",
    "Releases/lyrical/*",
    "Releases/makoa/*",
]
