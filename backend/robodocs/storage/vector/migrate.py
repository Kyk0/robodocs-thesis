"""Copy an index of the old layout (vectors on disk) into a new Qdrant collection."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping
from typing import Any

from qdrant_client import QdrantClient, models

from robodocs.storage.vector.chunks import Chunk, assign_sections
from robodocs.storage.vector.qdrant import DENSE, HybridStore, _in_sources, _scroll, _unit


def migrate_legacy(
    source: QdrantClient,
    source_collection: str,
    store: HybridStore,
    version: str,
    metadata: Mapping[str, Any],
    batch: int = 256,
    sites: Mapping[str, str] | None = None,
) -> int:
    params = source.get_collection(source_collection).config.params.vectors
    if not isinstance(params, models.VectorParams) or params.distance != models.Distance.COSINE:
        raise ValueError(f"{source_collection}: expected one unnamed cosine vector, got {params}")
    payloads = {
        p.id: p.payload for p in _scroll(source, source_collection, None, vectors=False, page=batch)
    }
    if not payloads:
        raise ValueError(f"collection {source_collection} is empty")
    order = sorted(payloads)
    chunks = dict(zip(order, assign_sections([payloads[i] for i in order], sites)))
    created = False
    try:
        store.create_version(version, params.size, metadata)
        created = True
        for start in range(0, len(order), batch):
            ids = order[start : start + batch]
            records = source.retrieve(
                source_collection, ids=ids, with_payload=False, with_vectors=True
            )
            vectors = {r.id: _legacy_vector(r.vector) for r in records}
            store.upsert(version, [(i, chunks[i], vectors[i]) for i in ids], batch)
        _check_copy(source, source_collection, store, version, chunks)
    except BaseException:
        if created:
            store.client.delete_collection(store.collection(version))
        raise
    return len(order)


def _check_copy(
    source: QdrantClient,
    source_collection: str,
    store: HybridStore,
    version: str,
    chunks: Mapping[int, Chunk],
) -> None:
    name = store.collection(version)
    written = store.client.count(name, exact=True).count
    if written != len(chunks):
        raise RuntimeError(f"migrated {written} points, expected {len(chunks)}")
    for src, expected in Counter(c.source for c in chunks.values()).items():
        flt = models.Filter(must=[_in_sources([src])])
        got = store.client.count(name, count_filter=flt, exact=True).count
        if got != expected:
            raise RuntimeError(f"source {src}: migrated {got} points, expected {expected}")
    ids = sorted(chunks)
    sample = ids[:: max(1, len(ids) // 20)]
    old = source.retrieve(source_collection, sample, with_vectors=True)
    new = {r.id: r.vector[DENSE] for r in store.client.retrieve(name, sample, with_vectors=True)}
    for r in old:
        # Qdrant stores cosine vectors normalised; old vectors are only close to length 1.
        pairs = zip(_unit(_legacy_vector(r.vector)), _unit(new[r.id]), strict=True)
        if not all(math.isclose(a, b, abs_tol=1e-5) for a, b in pairs):
            raise RuntimeError(f"vector of point {r.id} differs after migration")


def _legacy_vector(vector: Any) -> list[float]:
    if isinstance(vector, dict):
        (only,) = vector.values()
        return list(only)
    return list(vector)
