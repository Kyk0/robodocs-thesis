"""Index versions command line: list, activate, delete, migrate."""

import argparse
import json
import logging
from pathlib import Path

from qdrant_client import QdrantClient

from robodocs.indexing.build import config
from robodocs.indexing.build.indexer import sites
from robodocs.storage.vector.connect import qdrant_client
from robodocs.storage.vector.migrate import migrate_legacy
from robodocs.storage.vector.qdrant import HybridStore

log = logging.getLogger(__name__)


def describe(store: HybridStore) -> list[str]:
    active = store.active_collection()
    lines = []
    for version in store.versions():
        name = store.collection(version)
        meta = store.client.get_collection(name).config.metadata or {}
        count = store.client.count(name, exact=True).count
        mark = "*" if name == active else " "
        lines.append(f"{mark} {version:24} {count:7} chunks  built {meta.get('built', '?')}")
    return lines


def migrate(store: HybridStore, version: str, folder: Path, activate: bool) -> int:
    source = QdrantClient(path=str(folder / "qdrant"))
    try:
        info_file = folder / "index_info.json"
        metadata = json.loads(info_file.read_text()) if info_file.exists() else {}
        n = migrate_legacy(
            source,
            config.LEGACY_COLLECTION,
            store,
            version,
            {**metadata, "migrated_from": str(folder)},
            sites=sites(),
        )
    finally:
        source.close()
    if activate:
        store.activate(version)
    return n


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("command", choices=["list", "activate", "delete", "migrate"])
    ap.add_argument("version", nargs="?")
    ap.add_argument("--from-path", type=Path, help="old index folder (migrate)")
    ap.add_argument("--activate", action="store_true", help="activate after migrating")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if a.command != "list" and not a.version:
        ap.error(f"{a.command} needs a VERSION")
    store = HybridStore(qdrant_client(), alias=config.COLLECTION)
    try:
        if a.command == "list":
            log.info("\n".join(describe(store)) or "no versions")
        elif a.command == "activate":
            store.activate(a.version)
            config.INDEX_INFO.write_text(json.dumps(store.metadata(), indent=2))
            log.info(f"active: {a.version}")
        elif a.command == "delete":
            store.delete_version(a.version)
            log.info(f"deleted: {a.version}")
        else:
            if not a.from_path:
                ap.error("migrate needs --from-path")
            n = migrate(store, a.version, a.from_path, a.activate)
            if a.activate:
                config.INDEX_INFO.write_text(json.dumps(store.metadata(), indent=2))
            log.info(f"migrated {n} chunks into {a.version}{' (active)' if a.activate else ''}")
    finally:
        store.client.close()


if __name__ == "__main__":
    main()
