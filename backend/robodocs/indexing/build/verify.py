"""Verify step: check an index version against its manifest before activation."""

from __future__ import annotations

from pydantic import ValidationError
from qdrant_client import models

from robodocs.indexing.build.manifest import BuildManifest
from robodocs.indexing.sources.catalogue import Catalogue
from robodocs.storage.vector.chunks import SearchOptions
from robodocs.storage.vector.qdrant import DENSE, HybridStore

SELF_RETRIEVAL_TOP = 10


def _source_filter(key: str) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key="source", match=models.MatchValue(value=key))]
    )


def verify(store: HybridStore, version: str, catalogue: Catalogue, embed_model: str) -> list[str]:
    name = store.collection(version)
    if not store.client.collection_exists(name):
        return [f"collection {name} does not exist"]
    info = store.client.get_collection(name)
    try:
        manifest = BuildManifest.model_validate(info.config.metadata or {})
    except ValidationError as error:
        return [f"manifest of {version} is invalid: {error}"]

    problems = []
    if manifest.embed_model != embed_model:
        problems.append(f"embedding model {manifest.embed_model}, expected {embed_model}")
    unknown = sorted(set(manifest.sources) - set(catalogue))
    if unknown:
        problems.append(f"sources not in the catalogue: {unknown}")
    if not manifest.partial:
        missing = [k for k in catalogue if k not in manifest.sources]
        if missing:
            problems.append(f"catalogue sources missing from the build: {missing}")
    size = info.config.params.vectors[DENSE].size
    if size != manifest.dim:
        problems.append(f"vector size {size}, manifest says {manifest.dim}")
    total = store.client.count(name, exact=True).count
    recorded = sum(r.chunks for r in manifest.sources.values())
    if not total == manifest.chunks == recorded:
        problems.append(
            f"{total} points, manifest says {manifest.chunks} chunks ({recorded} by source)"
        )

    built = HybridStore(store.client, alias=name)
    for key, record in manifest.sources.items():
        count = store.client.count(name, count_filter=_source_filter(key), exact=True).count
        if count != record.chunks:
            problems.append(f"{key}: {count} chunks in the index, manifest says {record.chunks}")
        if count == 0:
            problems.append(f"{key}: no chunks")
            continue
        problem = _self_retrieval(built, name, key)
        if problem:
            problems.append(problem)
    return problems


def _self_retrieval(built: HybridStore, name: str, key: str) -> str | None:
    points, _ = built.client.scroll(
        name, scroll_filter=_source_filter(key), limit=1, with_payload=True, with_vectors=True
    )
    point = points[0]
    query = f"{point.payload['title']} {point.payload['text'][:200]}"
    options = SearchOptions(sources=(key,), limit=SELF_RETRIEVAL_TOP)
    hits = built.search(query, point.vector[DENSE], options)
    if point.id not in [h.id for h in hits]:
        return f"{key}: chunk {point.id} not found by its own title and vector"
    return None
