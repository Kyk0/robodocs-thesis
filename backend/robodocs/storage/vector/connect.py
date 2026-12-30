"""Open the Qdrant index: a Qdrant server (RAG_QDRANT_URL) or Qdrant local mode on disk."""

from __future__ import annotations

from qdrant_client import QdrantClient

from robodocs.config import Settings, get_settings
from robodocs.storage.vector.qdrant import HybridStore


def qdrant_client(settings: Settings | None = None) -> QdrantClient:
    settings = settings or get_settings()
    storage = settings.storage
    if storage.qdrant_url:
        key = storage.qdrant_api_key.get_secret_value()
        return QdrantClient(url=str(storage.qdrant_url), api_key=key or None)
    return QdrantClient(path=str(settings.paths.qdrant_local))


def open_store(settings: Settings | None = None) -> HybridStore:
    settings = settings or get_settings()
    local = settings.paths.qdrant_local
    alias = settings.storage.collection
    if not settings.storage.qdrant_url and not local.is_dir():
        raise FileNotFoundError(
            f"no index at {local}: build it with `python -m robodocs.indexing.build.pipeline run`, "
            "or set RAG_QDRANT_URL to a Qdrant server"
        )
    client = qdrant_client(settings)
    store = HybridStore(client, alias=alias)
    if store.active_collection() is None:
        client.close()
        raise LookupError(
            f"Qdrant has no alias {alias}: build an index "
            "(`python -m robodocs.indexing.build.pipeline run --activate`)"
        )
    return store
