"""Fetch step: update each source's clone to the newest commit of its ref."""

from __future__ import annotations

import logging
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from robodocs.indexing.sources.catalogue import Catalogue

log = logging.getLogger(__name__)
GIT_TIMEOUT = 600
NO_LFS = (
    "-c",
    "filter.lfs.process=",
    "-c",
    "filter.lfs.smudge=cat",
    "-c",
    "filter.lfs.required=false",
)


@dataclass(frozen=True)
class Clone:
    folder: Path
    repo: str
    ref: str
    sparse: tuple[str, ...] | None
    keys: tuple[str, ...]


def clones(catalogue: Catalogue, raw: Path, keys: Iterable[str] | None = None) -> list[Clone]:
    wanted = set(catalogue) if keys is None else set(keys)
    unknown = wanted - set(catalogue)
    if unknown:
        raise KeyError(f"unknown sources: {sorted(unknown)}")
    groups: dict[str, list[str]] = {}
    for key, source in catalogue.items():
        groups.setdefault(source.clone, []).append(key)
    out = []
    for name, members in groups.items():
        if not wanted.intersection(members):
            continue
        first = catalogue[members[0]]
        sparse_lists = [catalogue[k].sparse for k in members]
        sparse = (
            None
            if any(s is None for s in sparse_lists)
            else tuple(sorted({p for s in sparse_lists for p in s or ()}))
        )
        out.append(Clone(raw / name, first.repo, first.ref, sparse, tuple(members)))
    return out


def git(folder: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *NO_LFS, "-C", str(folder), *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=GIT_TIMEOUT,
    ).stdout.strip()


def head(folder: Path) -> str:
    return git(folder, "rev-parse", "HEAD")


def fetch(clone: Clone) -> str:
    if not (clone.folder / ".git").exists():
        clone.folder.mkdir(parents=True, exist_ok=True)
        git(clone.folder, "init", "-q")
        git(clone.folder, "remote", "add", "origin", clone.repo)
    else:
        git(clone.folder, "remote", "set-url", "origin", clone.repo)
    fetch_args = ["fetch", "-q", "--depth", "1"]
    if clone.sparse:
        git(clone.folder, "sparse-checkout", "set", "--cone", *clone.sparse)
        fetch_args.append("--filter=blob:none")
    elif (clone.folder / ".git" / "info" / "sparse-checkout").exists():
        git(clone.folder, "sparse-checkout", "disable")
    git(clone.folder, *fetch_args, "origin", clone.ref)
    git(clone.folder, "checkout", "-q", "--detach", "FETCH_HEAD")
    return head(clone.folder)


def fetch_all(clone_list: Iterable[Clone]) -> dict[str, str]:
    commits = {}
    for clone in clone_list:
        commit = fetch(clone)
        log.info("%-36s %s @ %s", clone.folder.name, clone.ref, commit[:10])
        commits.update(dict.fromkeys(clone.keys, commit))
    return commits


def checked_out(clone_list: Iterable[Clone]) -> dict[str, str]:
    commits = {}
    for clone in clone_list:
        if not (clone.folder / ".git").exists():
            raise FileNotFoundError(f"{clone.folder} is not fetched: run the fetch step first")
        commits.update(dict.fromkeys(clone.keys, head(clone.folder)))
    return commits


def parse_ls_remote(out: str, ref: str) -> str | None:
    rows = dict(reversed(line.split("\t")) for line in out.splitlines() if "\t" in line)
    for name in (f"refs/tags/{ref}^{{}}", f"refs/heads/{ref}", f"refs/tags/{ref}"):
        if name in rows:
            return rows[name]
    return None


def is_commit(ref: str) -> bool:
    return len(ref) == 40 and all(c in "0123456789abcdef" for c in ref)


def remote_commit(repo: str, ref: str) -> str | None:
    if is_commit(ref):
        return ref
    out = subprocess.run(
        ["git", "ls-remote", repo, ref, ref + "^{}"],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    ).stdout
    return parse_ls_remote(out, ref)
