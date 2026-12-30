"""Index pipeline command line: check, fetch, build, verify, activate."""

from __future__ import annotations

import argparse
import json
import logging
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from robodocs.config.base import ENV_FILE
from robodocs.indexing.build import config, fetch
from robodocs.indexing.build.indexer import embed_chunks, old_vectors, source_chunks, write_version
from robodocs.indexing.build.manifest import (
    BuildManifest,
    Chunking,
    SourceRecord,
    catalogue_digest,
    now,
    write_manifest,
)
from robodocs.indexing.build.verify import verify
from robodocs.indexing.sources.catalogue import Catalogue, load_catalogue
from robodocs.llm import Embedder, build_model_clients
from robodocs.llm.settings import ModelSettings
from robodocs.storage.vector.connect import qdrant_client
from robodocs.storage.vector.qdrant import HybridStore

log = logging.getLogger(__name__)


def new_version() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def reusable_vectors(store: HybridStore) -> dict[str, list[float]]:
    if store.active_collection() is None:
        return {}
    active = store.metadata()
    revision = active.get("embed_revision")
    if active.get("embed_model") != config.EMBED_MODEL or (
        revision is not None and revision != config.EMBED_REVISION
    ):
        log.info(
            "not reusing vectors: the active build was embedded with %s@%s, this build uses %s@%s",
            active.get("embed_model"),
            revision,
            config.EMBED_MODEL,
            config.EMBED_REVISION,
        )
        return {}
    return old_vectors(store)


def build(
    store: HybridStore,
    embedder: Embedder,
    catalogue: Catalogue,
    raw: Path,
    *,
    keys: Sequence[str] | None = None,
    version: str | None = None,
    fresh: bool = False,
    catalogue_path: Path | None = None,
) -> BuildManifest:
    started = time.monotonic()
    chosen = list(catalogue) if keys is None else [k for k in catalogue if k in keys]
    commits = fetch.checked_out(fetch.clones(catalogue, raw, chosen))
    legacy = catalogue.legacy(raw)
    chunks = [c for key in chosen for c in source_chunks(key, legacy[key], commits[key])]
    log.info("%d chunks from %d sources", len(chunks), len(chosen))
    vectors, embedded = embed_chunks(embedder, chunks, {} if fresh else reusable_vectors(store))
    sizes = {len(v) for v in vectors}
    if len(sizes) != 1:
        raise ValueError(f"vectors of sizes {sorted(sizes)} in one build: rebuild with --fresh")
    per_source = Counter(c["source"] for c in chunks)
    manifest = BuildManifest(
        version=version or new_version(),
        built=now(),
        seconds=round(time.monotonic() - started),
        catalogue_sha256=catalogue_digest(catalogue_path),
        embed_model=config.EMBED_MODEL,
        embed_revision=config.EMBED_REVISION,
        dim=len(vectors[0]),
        chunking=Chunking.current(),
        partial=keys is not None,
        chunks=len(chunks),
        embedded=embedded,
        sources={k: SourceRecord.of(catalogue[k], commits[k], per_source[k]) for k in chosen},
    )
    write_version(store, manifest.version, chunks, vectors, manifest.dump())
    write_manifest(config.DATA, manifest)
    log.info(
        "build %s: %d chunks, %d embedded, %d s",
        manifest.version,
        manifest.chunks,
        embedded,
        manifest.seconds,
    )
    return manifest


def verify_and_activate(
    store: HybridStore,
    version: str,
    catalogue: Catalogue,
    activate: bool,
    allow_partial: bool = False,
) -> bool:
    problems = verify(store, version, catalogue, config.EMBED_MODEL)
    for problem in problems:
        log.error("verify %s: %s", version, problem)
    if problems:
        return False
    log.info("verify %s: passed", version)
    if activate:
        metadata = store.client.get_collection(store.collection(version)).config.metadata or {}
        if metadata.get("partial") and not allow_partial:
            log.error(
                "not activated: %s is a partial build; pass --allow-partial to use it", version
            )
            return False
        store.activate(version)
        config.INDEX_INFO.write_text(json.dumps(store.metadata(), indent=2))
        log.info("active: %s", version)
    return True


def check(store: HybridStore, catalogue: Catalogue) -> list[str]:
    indexed = (store.metadata() if store.active_collection() else {}).get("sources", {})
    behind = []
    for key, source in catalogue.items():
        old = indexed.get(key, {}).get("commit")
        new = fetch.remote_commit(source.repo, source.ref)
        if old is None:
            state = "not indexed"
        elif new is None:
            state = f"ref {source.ref} not found upstream"
        else:
            state = "current" if old == new else "new commit"
        log.info(
            "%-26s %-12s indexed %-10s upstream %-10s %s",
            key,
            source.ref[:12],
            str(old)[:10],
            str(new)[:10],
            state,
        )
        if state in ("not indexed", "new commit"):
            behind.append(key)
    return behind


def _keys(text: str | None, catalogue: Catalogue) -> list[str] | None:
    if not text:
        return None
    keys = [k.strip() for k in text.split(",") if k.strip()]
    unknown = [k for k in keys if k not in catalogue]
    if unknown:
        raise SystemExit(f"unknown sources: {unknown}")
    return keys


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("command", choices=["check", "fetch", "build", "verify", "run"])
    ap.add_argument("version", nargs="?", help="build to verify (verify)")
    ap.add_argument("--sources", help="comma-separated source keys (default: all)")
    ap.add_argument("--version", dest="name", help="name of the new build (default: date-time)")
    ap.add_argument("--fresh", action="store_true", help="embed every chunk again")
    ap.add_argument("--activate", action="store_true", help="activate the build if it passes")
    ap.add_argument(
        "--allow-partial",
        action="store_true",
        help="let --activate use a build made with --sources",
    )
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    catalogue = load_catalogue()
    keys = _keys(a.sources, catalogue)
    if a.command == "verify" and not a.version:
        ap.error("verify needs a VERSION")

    if a.command in ("fetch", "run"):
        fetch.fetch_all(fetch.clones(catalogue, config.RAW, keys))
        if a.command == "fetch":
            return 0

    store = HybridStore(qdrant_client(), alias=config.COLLECTION)
    try:
        if a.command == "check":
            check(store, catalogue)
            return 0
        if a.command == "verify":
            return (
                0
                if verify_and_activate(store, a.version, catalogue, a.activate, a.allow_partial)
                else 1
            )
        models = build_model_clients(ModelSettings.from_env(ENV_FILE))
        try:
            manifest = build(
                store,
                models.embedder,
                catalogue,
                config.RAW,
                keys=keys if a.command == "build" else None,
                version=a.name,
                fresh=a.fresh,
            )
        finally:
            models.close()
        if a.command == "build":
            return 0
        return (
            0
            if verify_and_activate(store, manifest.version, catalogue, a.activate, a.allow_partial)
            else 1
        )
    finally:
        store.client.close()


if __name__ == "__main__":
    raise SystemExit(main())
