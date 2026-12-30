"""deploy/robodocs starts the app only from a clean commit with a passing "make check"."""

import os
import shutil
import socket
import stat
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]

FAKE_APP = """\
#!{python}
import http.server, os

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{{}}")

    def log_message(self, *args):
        pass

http.server.HTTPServer(("127.0.0.1", int(os.environ["RAG_PORT"])), Handler).serve_forever()
"""

EXTRA_MAKEFILE = "pass:\n\t@true\nfail:\n\t@false\n"


def run(cmd, cwd, env=None, check=True):
    return subprocess.run(
        cmd, cwd=cwd, env=env, check=check, text=True, capture_output=True, timeout=120
    )


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Checkout:
    def __init__(self, folder: Path, tools: Path):
        self.folder = folder
        (folder / "deploy").mkdir(parents=True)
        shutil.copy2(REPO / "deploy" / "robodocs", folder / "deploy" / "robodocs")
        shutil.copy2(REPO / "Makefile", folder / "Makefile")
        shutil.copy2(REPO / ".gitignore", folder / ".gitignore")
        (folder / "extra.mk").write_text(EXTRA_MAKEFILE)
        python = folder / "backend" / ".venv" / "bin" / "python"
        python.parent.mkdir(parents=True)
        python.write_text(FAKE_APP.format(python=sys.executable))
        python.chmod(python.stat().st_mode | stat.S_IEXEC)
        self.env = {
            **os.environ,
            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
            "RAG_PORT": str(free_port()),
        }
        self.env.pop("ROBODOCS_SKIP_CHECK_GATE", None)
        run(["git", "init", "-q", "-b", "main"], folder)
        self.commit("first")

    def commit(self, message):
        run(["git", "add", "-A"], self.folder)
        run([*GIT, "commit", "-q", "-m", message, "--allow-empty"], self.folder)

    def make_check(self, *checks):
        return run(
            ["make", "check", f"CHECKS={' '.join(checks)}"],
            self.folder,
            {**self.env, "MAKEFILES": "extra.mk"},
            check=False,
        )

    def deploy(self, *args, **env):
        return run(["deploy/robodocs", *args], self.folder, {**self.env, **env}, check=False)

    def stamp(self):
        path = self.folder / ".check-passed"
        return path.read_text().strip() if path.exists() else None

    def head(self):
        return run(["git", "rev-parse", "HEAD"], self.folder).stdout.strip()

    def app_started(self):
        return (self.folder / "logs" / "app.pid").exists()


@pytest.fixture
def checkout(tmp_path):
    tools = tmp_path / "tools"
    tools.mkdir()
    setsid = tools / "setsid"
    setsid.write_text('#!/bin/sh\nexec "$@"\n')
    setsid.chmod(0o755)
    repo = Checkout(tmp_path / "repo", tools)
    yield repo
    repo.deploy("stop", ROBODOCS_SKIP_CHECK_GATE="")


def test_a_failing_check_writes_no_stamp_and_deploy_refuses(checkout):
    assert checkout.make_check("fail").returncode != 0
    assert checkout.stamp() is None
    result = checkout.deploy("start")
    assert result.returncode == 1
    assert "no passing 'make check'" in result.stderr
    assert not checkout.app_started()


def test_a_failing_check_takes_back_an_earlier_stamp(checkout):
    assert checkout.make_check("pass").returncode == 0
    assert checkout.stamp() == checkout.head()
    assert checkout.make_check("fail").returncode != 0
    assert checkout.stamp() is None
    assert checkout.deploy("restart").returncode == 1


def test_a_dirty_tree_is_refused_even_after_a_passing_check(checkout):
    assert checkout.make_check("pass").returncode == 0
    (checkout.folder / "Makefile").write_text("# edited\n", encoding="utf-8")
    result = checkout.deploy("start")
    assert result.returncode == 1
    assert "uncommitted changes" in result.stderr
    assert not checkout.app_started()


def test_a_new_file_that_is_not_committed_is_refused_too(checkout):
    assert checkout.make_check("pass").returncode == 0
    (checkout.folder / "notes.txt").write_text("x")
    assert checkout.deploy("start").returncode == 1


def test_a_check_on_a_dirty_tree_writes_no_stamp(checkout):
    (checkout.folder / "notes.txt").write_text("x")
    result = checkout.make_check("pass")
    assert result.returncode == 0
    assert "no stamp" in result.stdout
    assert checkout.stamp() is None


def test_a_check_of_an_older_commit_does_not_cover_a_newer_one(checkout):
    assert checkout.make_check("pass").returncode == 0
    checkout.commit("second")
    result = checkout.deploy("start")
    assert result.returncode == 1
    assert not checkout.app_started()


def test_a_passing_check_on_a_clean_tree_allows_start_restart_and_stop(checkout):
    assert checkout.make_check("pass").returncode == 0
    started = checkout.deploy("start")
    assert started.returncode == 0, started.stderr
    assert "app: ready" in started.stdout
    assert checkout.app_started()
    restarted = checkout.deploy("restart")
    assert restarted.returncode == 0, restarted.stderr
    assert checkout.deploy("stop").returncode == 0


def test_models_without_the_app_need_no_check(checkout):
    result = checkout.deploy("stop", "llm")
    assert result.returncode == 0
    assert "refused" not in result.stderr


def test_the_documented_override_lets_an_unchecked_commit_start(checkout):
    result = checkout.deploy("start", ROBODOCS_SKIP_CHECK_GATE="1")
    assert result.returncode == 0, result.stderr
    assert "not verified" in result.stderr


def test_the_secret_scan_fails_when_gitleaks_is_missing(checkout):
    result = run(["make", "secrets", "GITLEAKS=gitleaks-is-not-here"], checkout.folder, check=False)
    assert result.returncode != 0
    assert "is not installed" in result.stdout


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks is not installed")
def test_the_secret_scan_finds_a_planted_token_and_passes_a_clean_repo(checkout):
    shutil.copy2(REPO / ".gitleaks.toml", checkout.folder / ".gitleaks.toml")
    clean = run(["make", "secrets"], checkout.folder, check=False)
    assert clean.returncode == 0, clean.stdout + clean.stderr
    # Built at run time so that this file holds no token itself.
    token = "ghp_" + "".join(chr(97 + (i * 7) % 26) if i % 3 else str(i % 10) for i in range(36))
    (checkout.folder / "settings.txt").write_text(f"token = {token}\n")
    found = run(["make", "secrets"], checkout.folder, check=False)
    assert found.returncode != 0
    assert token not in found.stdout + found.stderr
    assert "leaks found" in found.stdout + found.stderr
