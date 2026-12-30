"""Hybrid search on one Qdrant collection: dense vectors and BM25, fused with RRF."""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import Any

from qdrant_client import QdrantClient, models

from robodocs.storage.vector.chunks import _VERSION, Chunk, Hit, SearchOptions

DEFAULT_ALIAS = "robodocs_chunks"
DENSE = "dense"
TEXT = "text"
TITLE = "title"


class HybridStore:
    def __init__(self, client: QdrantClient, alias: str = DEFAULT_ALIAS) -> None:
        self.client = client
        self.alias = alias

    def collection(self, version: str) -> str:
        if not _VERSION.fullmatch(version):
            raise ValueError(f"bad index version {version!r}: use a-z, 0-9, _ and -")
        return f"{self.alias}_{version}"

    def create_version(self, version: str, dim: int, metadata: Mapping[str, Any]) -> str:
        name = self.collection(version)
        if self.client.collection_exists(name):
            raise FileExistsError(f"collection {name} already exists")
        self.client.create_collection(
            name,
            vectors_config={DENSE: models.VectorParams(size=dim, distance=models.Distance.COSINE)},
            metadata={**metadata, "index_version": version},
        )
        bm25 = models.TextIndexParams(
            type=models.TextIndexType.TEXT,
            phrase_matching=True,
            scoring=models.TextScoringParams(type=models.TextScoringType.BM25),
        )
        for field in (TEXT, TITLE):
            self.client.create_payload_index(name, field, bm25)
        for field in ("source", "doc_type", "section_id", "page_id"):
            self.client.create_payload_index(name, field, models.PayloadSchemaType.KEYWORD)
        for field in ("part", "chunk_index"):
            self.client.create_payload_index(name, field, models.PayloadSchemaType.INTEGER)
        return name

    def upsert(
        self,
        version: str,
        points: Sequence[tuple[int, Chunk, Sequence[float]]],
        batch: int = 256,
    ) -> None:
        name = self.collection(version)
        for start in range(0, len(points), batch):
            self.client.upsert(
                name,
                points=[
                    models.PointStruct(id=i, vector={DENSE: list(v)}, payload=c.model_dump())
                    for i, c, v in points[start : start + batch]
                ],
            )

    def activate(self, version: str) -> None:
        name = self.collection(version)
        if not self.client.collection_exists(name):
            raise LookupError(f"collection {name} does not exist")
        ops: list[models.AliasOperations] = []
        if self.active_collection() is not None:
            ops.append(
                models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=self.alias))
            )
        ops.append(
            models.CreateAliasOperation(
                create_alias=models.CreateAlias(collection_name=name, alias_name=self.alias)
            )
        )
        self.client.update_collection_aliases(change_aliases_operations=ops)

    def active_collection(self) -> str | None:
        for a in self.client.get_aliases().aliases:
            if a.alias_name == self.alias:
                return a.collection_name
        return None

    def metadata(self) -> dict[str, Any]:
        return dict(self.client.get_collection(self.alias).config.metadata or {})

    def search(self, text: str, vector: Sequence[float], options: SearchOptions) -> list[Hit]:
        lists = _lists(text, vector, options)
        if not lists:
            return []
        results = self.client.query_batch_points(self.alias, list(lists.values()))
        ranked = {name: _ordered(res.points) for name, res in zip(lists, results)}
        ranks = {
            name: {p.id: (r, p.score) for r, p in enumerate(points, 1)}
            for name, points in ranked.items()
        }
        payloads = {p.id: p.payload for points in ranked.values() for p in points}
        if len(ranks) == 1:
            (only,) = ranks.values()
            scores = {i: score for i, (_, score) in only.items()}
        else:
            scores = rrf(ranks.values(), options.rrf_k)
        hits = []
        for i in sorted(scores, key=lambda i: (-scores[i], i))[: options.limit]:
            dense_rank, dense_score = ranks.get("dense", {}).get(i, (None, None))
            bm25_rank, bm25_score = ranks.get("bm25", {}).get(i, (None, None))
            hits.append(
                Hit(
                    id=i,
                    chunk=Chunk(**payloads[i]),
                    score=scores[i],
                    dense_rank=dense_rank,
                    dense_score=dense_score,
                    bm25_rank=bm25_rank,
                    bm25_score=bm25_score,
                )
            )
        return hits

    def get(self, ids: Sequence[int]) -> dict[int, Chunk]:
        points = self.client.retrieve(self.alias, ids=list(ids), with_payload=True)
        return {p.id: Chunk(**p.payload) for p in points}

    def neighbours(self, chunk: Chunk, span: int = 1) -> list[tuple[int, Chunk]]:
        flt = models.Filter(
            must=[
                models.FieldCondition(
                    key="section_id", match=models.MatchValue(value=chunk.section_id)
                ),
                models.FieldCondition(
                    key="part",
                    range=models.Range(gte=chunk.part - span, lte=chunk.part + span),
                ),
            ],
            must_not=[models.FieldCondition(key="part", match=models.MatchValue(value=chunk.part))],
        )
        found = [
            (p.id, Chunk(**p.payload)) for p in _scroll(self.client, self.alias, flt, vectors=False)
        ]
        return sorted(found, key=lambda x: x[1].part)

    def all_chunks(self) -> list[tuple[int, Chunk]]:
        found = [(p.id, Chunk(**p.payload)) for p in _scroll(self.client, self.alias, None, False)]
        return sorted(found, key=lambda x: x[0])

    def all_points(self, version: str | None = None) -> list[tuple[int, Chunk, list[float]]]:
        name = self.collection(version) if version else self.alias
        found = [
            (p.id, Chunk(**p.payload), list(p.vector[DENSE]))
            for p in _scroll(self.client, name, None, vectors=True)
        ]
        return sorted(found, key=lambda x: x[0])

    def versions(self) -> list[str]:
        prefix = self.alias + "_"
        names = [c.name for c in self.client.get_collections().collections]
        return sorted(n[len(prefix) :] for n in names if n.startswith(prefix))

    def delete_version(self, version: str) -> None:
        name = self.collection(version)
        if name == self.active_collection():
            raise ValueError(f"{version} is the active version; activate another one first")
        if not self.client.delete_collection(name):
            raise LookupError(f"collection {name} does not exist")

    def page(self, page_id: str) -> list[tuple[int, Chunk]]:
        flt = models.Filter(
            must=[models.FieldCondition(key="page_id", match=models.MatchValue(value=page_id))]
        )
        found = [(p.id, Chunk(**p.payload)) for p in _scroll(self.client, self.alias, flt, False)]
        return sorted(found, key=lambda x: x[1].chunk_index)

    def known_words(self, words: Sequence[str], sources: Sequence[str] | None) -> set[str]:
        known = set()
        for w in {w.lower() for w in words}:
            should = [
                models.FieldCondition(key=f, match=models.MatchPhrase(phrase=w))
                for f in (TEXT, TITLE)
            ]
            must = [_in_sources(sources)] if sources else []
            flt = models.Filter(must=must, should=should)
            if self.client.count(self.alias, count_filter=flt, exact=True).count:
                known.add(w)
        return known


def _unit(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


def _lists(
    text: str, vector: Sequence[float], options: SearchOptions
) -> dict[str, models.QueryRequest]:
    flt = _filter(options)
    size = (
        options.candidates if options.mode == "hybrid" else max(options.candidates, options.limit)
    )
    lists = {}
    if options.mode != "bm25":
        lists["dense"] = models.QueryRequest(
            query=list(vector), using=DENSE, filter=flt, limit=size, with_payload=True
        )
    if options.mode != "dense" and text.strip():
        lists["bm25"] = _request(_keyword(text, flt, options, size), size)
    return lists


def rrf(ranks: Iterable[Mapping[int, tuple[int, float]]], k: int) -> dict[int, float]:
    scores: dict[int, float] = {}
    for one in ranks:
        for i, (rank, _) in one.items():
            scores[i] = scores.get(i, 0.0) + 1 / (k + rank)
    return scores


def _in_sources(sources: Sequence[str]) -> models.FieldCondition:
    return models.FieldCondition(key="source", match=models.MatchAny(any=list(sources)))


def _filter(options: SearchOptions) -> models.Filter | None:
    must = [_in_sources(options.sources)] if options.sources else []
    must_not = []
    if options.exclude_doc_types:
        excluded = models.MatchAny(any=list(options.exclude_doc_types))
        must_not.append(models.FieldCondition(key="doc_type", match=excluded))
    return models.Filter(must=must, must_not=must_not) if must or must_not else None


def _bm25(
    field: str, text: str, flt: models.Filter | None, options: SearchOptions, size: int
) -> models.Prefetch:
    params = models.Bm25Params(k=options.bm25_k1, b=options.bm25_b)
    query = models.TextQueryInput(query=text, scoring=models.Bm25Scoring(bm25=params))
    return models.Prefetch(query=models.TextQuery(text=query), using=field, filter=flt, limit=size)


def _keyword(
    text: str, flt: models.Filter | None, options: SearchOptions, size: int
) -> models.Prefetch:
    body = _bm25(TEXT, text, flt, options, size)
    if options.title_weight == 0:
        return body
    formula = models.SumExpression(
        sum=["$score[0]", models.MultExpression(mult=[options.title_weight, "$score[1]"])]
    )
    return models.Prefetch(
        prefetch=[body, _bm25(TITLE, text, flt, options, size)],
        query=models.FormulaQuery(formula=formula, defaults={"$score[0]": 0.0, "$score[1]": 0.0}),
        filter=flt,
        limit=size,
    )


def _request(p: models.Prefetch, limit: int) -> models.QueryRequest:
    return models.QueryRequest(
        prefetch=p.prefetch,
        query=p.query,
        using=p.using,
        filter=p.filter,
        limit=limit,
        with_payload=True,
    )


def _ordered(points: Sequence[models.ScoredPoint]) -> list[models.ScoredPoint]:
    return sorted(points, key=lambda p: (-p.score, p.id))


def _scroll(
    client: QdrantClient, collection: str, flt: models.Filter | None, vectors: bool, page: int = 256
) -> Iterator[models.Record]:
    offset = None
    while True:
        points, offset = client.scroll(
            collection,
            scroll_filter=flt,
            limit=page,
            offset=offset,
            with_payload=True,
            with_vectors=vectors,
        )
        yield from points
        if offset is None:
            return
