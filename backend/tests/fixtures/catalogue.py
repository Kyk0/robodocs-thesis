"""Small catalogue files for the indexing tests."""

import textwrap
from pathlib import Path

ENTRY = """
{key}:
  label: {label}
  tool: Tool {key}
  domain: middleware
  repo: https://github.com/example/{key}
  ref: main
  dir: {key}/docs
  url: https://docs.example/{key}/{{path}}.html
  stack_words: [{key}]
  licence: CC-BY-4.0
  terms: https://github.com/example/{key}/blob/main/LICENSE
"""


def entry(key: str, label: str | None = None) -> str:
    return textwrap.dedent(ENTRY).format(key=key, label=label or f"{key.title()} 1.0")


def write_catalogue(folder: Path, *keys: str, extra: str = "") -> Path:
    path = folder / "catalogue.yaml"
    path.write_text("".join(entry(k) for k in keys) + extra)
    return path
