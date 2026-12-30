"""The commands of the developer guide are run by hand, so they must read .env themselves."""

import subprocess
import sys
from pathlib import Path

from robodocs.config import base
from robodocs.llm.settings import ModelSettings
from robodocs.storage.sql import migrate

ROOT = Path(__file__).resolve().parents[4]


def test_the_builder_takes_folder_and_chunk_size_from_the_env_file(tmp_path):
    (tmp_path / ".env").write_text(f"RAG_DATA={tmp_path}/docs\nRAG_MAX_CHUNK_CHARS=900\n")
    code = (
        "from pathlib import Path\n"
        "from robodocs.config import base\n"
        f"base.ENV_FILE = Path({str(tmp_path / '.env')!r})\n"
        "from robodocs.indexing.build import config\n"
        "print(config.RAW, config.MAX_CHUNK_CHARS, config.COLLECTION)"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        env={"PYTHONPATH": str(ROOT / "backend")},
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert out.split() == [f"{tmp_path}/docs/raw", "900", "robodocs_chunks"]


def test_the_model_addresses_come_from_the_env_file_and_the_environment_wins(tmp_path, monkeypatch):
    monkeypatch.delenv("ROBODOCS_MODELS_BACKEND")
    env = tmp_path / ".env"
    names = ("LLM", "EMBED", "RERANK")
    env.write_text("".join(f"ROBODOCS_MODELS_{n}_BASE_URL=http://file/{n}\n" for n in names))
    monkeypatch.setenv("ROBODOCS_MODELS_LLM_BASE_URL", "http://shell")
    settings = ModelSettings.from_env(env)
    assert settings.embed_base_url == "http://file/EMBED"
    assert settings.llm_base_url == "http://shell"


def test_the_upgrade_makes_the_folder_of_a_new_accounts_database(tmp_path):
    migrate.upgrade_url(f"sqlite:///{tmp_path}/new/folder/app.db")
    assert (tmp_path / "new/folder/app.db").is_file()


def test_files_that_the_services_leave_behind_do_not_block_the_start():
    names = [".env", ".check-passed", ".qdrant-initialized", "logs/app.pid"]
    ignored = subprocess.run(
        ["git", "check-ignore", *names], cwd=base.PROJECT_ROOT, capture_output=True, text=True
    ).stdout.split()
    assert ignored == names
