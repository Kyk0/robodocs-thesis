"""Build step: turn sources into chunks and write them into an index version."""

import fnmatch
import logging
from collections.abc import Mapping, Sequence
from typing import Any

from robodocs.indexing.build import config
from robodocs.indexing.parsers.cpp_api import cpp_api_chunks
from robodocs.indexing.parsers.examples import example_chunks
from robodocs.indexing.parsers.markdown import (
    chunk_markdown,
    hf_slug,
    md_slug,
    nav_pages,
    sphinx_md_slug,
)
from robodocs.indexing.parsers.mujoco import mujoco_chunks
from robodocs.indexing.parsers.python_api import api_chunks
from robodocs.indexing.parsers.ros2_control import prepare_control
from robodocs.indexing.parsers.rst import chunk_file, slug, tables_to_sentences
from robodocs.indexing.parsers.rst_includes import expand_includes
from robodocs.indexing.parsers.sphinx import expand as expand_sphinx
from robodocs.indexing.parsers.sphinx import read_substitutions
from robodocs.indexing.sources.catalogue import load_catalogue
from robodocs.llm import Embedder
from robodocs.storage.vector.chunks import assign_sections
from robodocs.storage.vector.qdrant import HybridStore

log = logging.getLogger(__name__)
EMBED_BATCH = 256


def repo_root(s):
    d = s["dir"]
    while d.parent != config.RAW:
        d = d.parent
    return d


def mkdocs_path(rel):
    if rel == "index" or rel.endswith("/index"):
        return rel[: -len("index")]
    return rel + "/"


def source_chunks(key, s, commit):
    chunks = []
    if s.get("kind") == "mujoco":
        return mujoco_chunks(
            key, s, commit, config.MAX_CHUNK_CHARS, config.HARD_MAX_CHARS, config.MIN_CHUNK_CHARS
        )
    if s.get("kind") == "python_api":
        root = repo_root(s)
        for c in api_chunks(
            [root / r for r in s["code_roots"]],
            root / s["docs_dir"],
            config.MAX_CHUNK_CHARS,
            config.HARD_MAX_CHARS,
        ):
            qualname = c["symbol"][len(c["module"]) + 1 :]
            a, b = c["lines"]
            permalink = (
                f"{s['repo']}/blob/{commit}/{c['path'].relative_to(root).as_posix()}#L{a}-L{b}"
            )
            doc_url = (
                s.get("url") and s["url"].format(path=c["page"]) + f"#{c['page_module']}.{qualname}"
            )
            chunks.append(
                {
                    "source": key,
                    "version": s["label"],
                    "file": c["page"],
                    "title": c["symbol"],
                    "url": doc_url or permalink,
                    "source_url": permalink,
                    "doc_type": "api",
                    "text": c["text"],
                }
            )
        return chunks
    if s.get("kind") == "cpp_api":
        root = repo_root(s)
        for c in cpp_api_chunks(
            s["packages"],
            root,
            config.MAX_CHUNK_CHARS,
            config.HARD_MAX_CHARS,
            config.CPP_UNDOCUMENTED,
        ):
            rel = c["path"].relative_to(root).as_posix()
            a, b = c["lines"]
            permalink = f"{s['repo']}/blob/{commit}/{rel}#L{a}-L{b}"
            chunks.append(
                {
                    "source": key,
                    "version": s["label"],
                    "file": c["page"] or rel,
                    "title": c["symbol"],
                    "url": s["url"].format(path=c["page"]) if c["page"] else permalink,
                    "source_url": permalink,
                    "doc_type": "api",
                    "text": c["text"],
                }
            )
        return chunks
    if s.get("kind") == "example_code":
        root = repo_root(s)
        for c in example_chunks(root, s["include"], s["exclude"], config.MAX_CHUNK_CHARS):
            a, b = c["lines"]
            permalink = f"{s['repo']}/blob/{commit}/{c['path']}#L{a}-L{b}"
            chunks.append(
                {
                    "source": key,
                    "version": s["label"],
                    "file": c["path"],
                    "title": c["title"],
                    "url": permalink,
                    "source_url": permalink,
                    "doc_type": "example",
                    "text": c["text"],
                }
            )
        return chunks
    markdown = s.get("kind") == "markdown"
    if s.get("nav"):
        pages = [(name, f, name + "/") for name, f in nav_pages(repo_root(s), s["nav"])]
    else:
        files = sorted(s["dir"].rglob("*" + s.get("ext", ".md") if markdown else "*.rst"))
        rels = [f.relative_to(s["dir"]).with_suffix("").as_posix() for f in files]
        pages = [
            (rel, f, mkdocs_path(rel) if markdown and not s.get("html_urls") else rel)
            for rel, f in zip(rels, files)
        ]
    slugger = {"sphinx": sphinx_md_slug, "hf": hf_slug}.get(s.get("anchors"), md_slug)
    for rel, f, url_path in pages:
        if any(fnmatch.fnmatch(rel, pattern) for pattern in s["skip"]):
            continue
        if s.get("only") and not any(fnmatch.fnmatch(rel, pattern) for pattern in s["only"]):
            continue
        page_url = s["url"].format(path=url_path)
        is_notes = (
            any(fnmatch.fnmatch(rel, p) for p in s.get("release_notes", config.RELEASE_NOTES))
            and rel not in s["own_release_notes"]
        )
        text = f.read_text(errors="ignore")
        if s.get("kind") == "ros2_control":
            text = prepare_control(text, f.parent, repo_root(s), s["distro"], commit)
        if s.get("tables_to_text"):
            text = tables_to_sentences(text)
        if s.get("expand_includes"):
            text = expand_includes(text, f.parent, repo_root(s))
        if s.get("sphinx_expand"):
            srcdir = repo_root(s) / s["sphinx_expand"]["srcdir"]
            subs = read_substitutions([srcdir / a for a in s["sphinx_expand"]["aliases"]])
            text = expand_sphinx(text, f.parent, srcdir, repo_root(s), subs)
        if markdown:
            parts = chunk_markdown(
                text,
                config.MAX_CHUNK_CHARS,
                config.HARD_MAX_CHARS,
                config.MIN_CHUNK_CHARS,
                s.get("variables"),
                slugger,
                config.CHUNK_OVERLAP_BLOCKS,
            )
        else:
            parts = chunk_file(
                text,
                config.MAX_CHUNK_CHARS,
                config.HARD_MAX_CHARS,
                config.MIN_CHUNK_CHARS,
                config.CHUNK_OVERLAP_BLOCKS,
            )
        for c in parts:
            h = c["headings"]
            anchor = c["anchor"] if markdown else slug(h[-1]) if h else ""
            chunks.append(
                {
                    "source": key,
                    "version": s["label"],
                    "file": rel,
                    "title": " > ".join(h) or rel,
                    "url": page_url + (f"#{anchor}" if len(h) > 1 else ""),
                    "doc_type": "release_notes" if is_notes else "guide",
                    "text": c["text"],
                }
            )
    return chunks


def embed_text(c):
    return f"{c['version']} | {c['title']}\n\n{c['text']}"


def sites() -> dict[str, str]:
    return {key: source.tool for key, source in load_catalogue().items()}


def embed_chunks(
    embedder: Embedder, chunks: Sequence[dict], reuse: Mapping[str, list[float]] | None = None
) -> tuple[list[list[float]], int]:
    if not chunks:
        raise ValueError("no chunks to index")
    texts = [embed_text(c) for c in chunks]
    vectors = dict(reuse or {})
    todo = sorted({t for t in texts if t not in vectors})
    for start in range(0, len(todo), EMBED_BATCH):
        batch = todo[start : start + EMBED_BATCH]
        vectors.update(zip(batch, embedder.embed_documents(batch)))
        log.info("embedded %d of %d chunks", min(start + EMBED_BATCH, len(todo)), len(todo))
    return [vectors[t] for t in texts], len(todo)


def write_version(
    store: HybridStore,
    version: str,
    chunks: Sequence[dict],
    vectors: Sequence[Sequence[float]],
    metadata: Mapping[str, Any],
) -> None:
    try:
        store.create_version(version, len(vectors[0]), metadata)
    except FileExistsError as error:
        raise FileExistsError(
            f"{error}: choose another --version, or remove the old build with "
            f"`python -m robodocs.storage.vector.versions delete {version}`"
        ) from None
    payloads = assign_sections(list(chunks), sites())
    store.upsert(version, [(i, c, v) for i, (c, v) in enumerate(zip(payloads, vectors))])


def old_vectors(store: HybridStore) -> dict[str, list[float]]:
    if store.active_collection() is None:
        return {}
    return {embed_text(c.model_dump()): v for _, c, v in store.all_points()}
