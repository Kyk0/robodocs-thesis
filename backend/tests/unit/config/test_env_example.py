""".env.example lists every setting that the code reads, and nothing else."""

import re
from pathlib import Path

from robodocs.config import Settings, env_names
from robodocs.llm.settings import ENV_PREFIX, ModelSettings

ROOT = Path(__file__).resolve().parents[4]
EXAMPLE = ROOT / ".env.example"
ONE_COMMAND = {"ROBODOCS_SKIP_CHECK_GATE", "PYTHONPATH", "BASH_SOURCE"}


def listed():
    return re.findall(r"^([A-Z_0-9]+)=", EXAMPLE.read_text(), re.M)


def read_by_the_code():
    script = set(re.findall(r"\$\{([A-Z][A-Z_0-9]+)", (ROOT / "deploy/robodocs").read_text()))
    models = {ENV_PREFIX + field.upper() for field in ModelSettings.model_fields}
    builder = (ROOT / "backend/robodocs/indexing/build/config.py").read_text()
    build = {f"RAG_{name}" for name in re.findall(r'_env\("([A-Z_]+)"', builder)}
    return set(env_names()) | models | build | (script - ONE_COMMAND)


def test_the_example_lists_exactly_the_settings_the_code_reads():
    assert set(listed()) == read_by_the_code()
    assert len(listed()) == len(set(listed()))


def test_the_example_switches_the_guard_on_and_holds_no_secret():
    values = dict(re.findall(r"^([A-Z_0-9]+)=(.*)$", EXAMPLE.read_text(), re.M))
    assert values["RAG_SAFETY_ENABLED"] == values["RAG_SAFETY_BLOCK_CONTROVERSIAL"] == "true"
    secrets = [n for n in values if re.search(r"KEY$|CODE$", n)]
    assert secrets and not any(values[n] for n in secrets)


def test_the_filled_in_example_is_a_valid_configuration(tmp_path, monkeypatch):
    for name in read_by_the_code():
        monkeypatch.delenv(name, raising=False)
    key = "A" * 43 + "="
    text = EXAMPLE.read_text().replace("APP_SECRET_KEY=\n", f"APP_SECRET_KEY={key}\n")
    env = tmp_path / ".env"
    env.write_text(text)
    settings = Settings.load(env_file=env)
    assert settings.auth.auth_mode == "accounts" and settings.safety.enabled
