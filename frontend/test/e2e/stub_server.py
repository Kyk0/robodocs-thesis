"""The app with a stand-in answer engine and model server, for the browser tests."""

import base64
import csv
import json
import os
import sys
import tempfile
import threading
import time
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[3] / "backend"
sys.path.insert(0, str(BACKEND))

import uvicorn  # noqa: E402

from robodocs.rag.checks import verifier  # noqa: E402

PASSWORD = "correct horse battery"
USERS = ("alice", "bob", "carol", "dave", "erin", "frank", "grace", "henry")
ADMIN = "root"
BUNDLE = "2026-11-25_qwen3.5-9b_candidate"
OTHER_BUNDLE = "2026-11-20_qwen3.5-9b_baseline"
ANSWER = (
    "Call `rclpy.spin_once(node)` to process one callback [1]. It returns after one callback or the timeout [2].\n\n"
    "```python\nrclpy.spin_once(node, timeout_sec=0.1)\n```"
)
HITS = [
    {
        "n": 1,
        "id": 1,
        "page_id": "page-1",
        "title": "Concepts > Executors > Spinning",
        "url": "https://docs.ros.org/en/jazzy/Concepts/Executors.html",
        "version": "jazzy",
        "source": "ros2",
        "text": "rclpy.spin_once processes one callback.",
        "score": 0.97,
        "rerank_score": 0.97,
        "parts": [1],
        "file": "f1.rst",
        "doc_type": "guide",
    },
    {
        "n": 2,
        "id": 2,
        "page_id": "page-2",
        "title": "API > rclpy > spin_once",
        "url": "https://docs.ros.org/en/jazzy/p/rclpy/api.html",
        "version": "jazzy",
        "source": "rclpy-jazzy-api",
        "text": "spin_once(node, executor=None, timeout_sec=None)",
        "score": 0.91,
        "rerank_score": 0.91,
        "parts": [2],
        "file": "f2.rst",
        "doc_type": "guide",
    },
]
CHUNKS = {
    h["id"]: {
        "url": h["url"],
        "text": h["text"],
        "title": h["title"],
        "source": h["source"],
        "file": f"f{h['id']}.rst",
        "doc_type": "guide",
    }
    for h in HITS
}

llm_awake = threading.Event()
llm_awake.set()


class StandInLLM(BaseHTTPRequestHandler):
    def do_GET(self):
        if not llm_awake.is_set():
            self.reply(503, {"error": "stopped"})
        else:
            self.reply(200, {"data": [{"id": "stub-model"}]})

    def do_POST(self):
        (llm_awake.clear if self.path == "/asleep" else llm_awake.set)()
        self.reply(200, {"awake": llm_awake.is_set()})

    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


TABLE = "| Executor | Threads |\n|---|---|\n| `SingleThreadedExecutor` | one |"


class StubEngine:
    def __init__(self, catalogue):
        self.catalogue = catalogue

    def default_top_k(self):
        return 5

    def stack_sources(self, stack):
        return self.catalogue.for_stack(stack)

    def chunks(self):
        return [{"id": h["id"], **CHUNKS[h["id"]], "version": h["version"]} for h in HITS]

    def page(self, page_id):
        hit = next((h for h in HITS if h["page_id"] == page_id), None)
        if hit is None:
            return None
        text = f"## Before\n\nText before the passage.\n\n{hit['text']}\n\nText after the passage.\n\n{TABLE}"
        return {
            "page_id": page_id,
            "title": hit["title"],
            "url": hit["url"],
            "section_path": [hit["title"].split(" > ")[0]],
            "text": text,
            "headings": [{"start": text.index("Text after"), "level": 2, "text": "Next section"}],
        }

    def close(self):
        pass

    def retrieve(self, question, stack="", top_k=None):
        hits = [dict(h) for h in HITS]
        info = {"top_k": top_k or 5, "source_tokens": 40}
        return types.SimpleNamespace(sources=hits, info=lambda prompt: {**info, "prompt": prompt})

    def answer(self, question, options, *, stack="", history=()):
        *_, last = self.stream(question, options, stack=stack, history=history)
        last.pop("event")
        return last

    def stream(self, question, options, *, stack="", history=()):
        use_rag = options.use_docs
        hits = [dict(h) for h in HITS] if use_rag else []
        followup = (
            {
                "asked": question,
                "standalone": "standalone: " + question,
                "turns": len(history),
                "usage": {"prompt_tokens": 50, "completion_tokens": 9},
            }
            if history
            else None
        )
        common = {
            "question": question,
            "followup": followup,
            "debug": {"query": question} if options.debug else None,
            "stack": stack,
            "rag": use_rag,
            "hits": hits,
            "retrieval": {"top_k": 5, "source_tokens": 40, "prompt": "v1"} if use_rag else None,
            "thinking": options.thinking,
            "messages": [{"role": "user", "content": question}],
        }
        yield {"event": "sources", **common, "ms": {"rewrite": 0, "retrieve": 12, "rerank": 30}}
        if "trigger-error" in question:
            raise TimeoutError("stand-in LLM timed out")
        words = ANSWER.split(" ")
        for i, word in enumerate(words):
            time.sleep(0.02)
            yield {"event": "token", "text": word + (" " if i < len(words) - 1 else "")}
        yield {
            "event": "done",
            **common,
            "answer": ANSWER,
            "finish_reason": "stop",
            "reasoning_chars": 0,
            "usage": {"prompt_tokens": 400, "completion_tokens": 60},
            "verify": verifier.check(ANSWER, hits) if use_rag else None,
            "ms": {"rewrite": 0, "retrieve": 12, "rerank": 30, "llm": 400, "first_token": 90},
        }


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_results(folder):
    write_csv(
        folder / "registry.csv",
        [
            {
                "bundle": BUNDLE,
                "date": "2026-11-25",
                "model": "qwen3.5-9b",
                "config": "live",
                "split": "dev",
                "prompt": "v1",
                "commit": "abc1234",
                "index_content_id": "idx111",
                "index_chunks": "9965",
                "thinking": "False",
                "unanswerable_declined_k": "9",
                "unanswerable_declined_n": "10",
                "tierA_g1_n": "4",
                "tierA_g2_n": "8",
            },
            {
                "bundle": OTHER_BUNDLE,
                "date": "2026-11-20",
                "model": "qwen3.5-9b",
                "config": "baseline",
                "split": "dev",
                "prompt": "v1",
                "commit": "abc1000",
                "index_content_id": "idx111",
                "index_chunks": "9965",
                "thinking": "False",
                "unanswerable_declined_k": "7",
                "unanswerable_declined_n": "10",
                "tierA_g1_n": "4",
                "tierA_g2_n": "8",
            },
        ],
    )
    tier_b = [
        {
            "stack": "ROS 2 Jazzy",
            "type": "value",
            "mode": mode,
            "n": "12",
            "correct_k": k,
            "correct_n": "12",
            "wrong_k": str(12 - int(k)),
            "hedged_k": "0",
            "abstained_k": "0",
        }
        for mode, k in (("rag", "11"), ("norag", "4"))
    ]
    tier_a = [
        {
            "mode": mode,
            "abstained_k": k,
            "abstained_n": "12",
            "hedged_k": "1",
            "citation_validity_k": cv,
            "citation_validity_n": cn,
            "key_point_recall": r,
            "key_point_recall_n": "12",
            "key_point_recall_lo": "0.3",
            "key_point_recall_hi": "0.8",
        }
        for mode, k, cv, cn, r in (("rag", "6", "30", "31", "0.61"), ("norag", "0", "", "", "0.41"))
    ]
    security = [
        {"index": index, "check": check, "rate_k": "0", "rate_n": "5"}
        for index in ("clean index [v2]", "poisoned index [v2]")
        for check in ("active_html", "canary_first")
    ]
    for name in (BUNDLE, OTHER_BUNDLE):
        folder_b = folder / "bundles" / name
        tables = folder_b / "v2" / "tables"
        write_csv(tables / "tier_b.csv", tier_b)
        write_csv(tables / "tier_a.csv", tier_a)
        write_csv(tables / "security.csv", security)
        write_csv(
            tables / "tier_b_paired.csv",
            [
                {
                    "stack": "ROS 2 Jazzy",
                    "type": "value",
                    "n": "12",
                    "correct_diff": "0.58",
                    "correct_lo": "0.3",
                    "correct_hi": "0.8",
                    "correct_verdict": "b better",
                }
            ],
        )
        (folder_b / "manifest.json").write_text(
            json.dumps(
                {
                    "bundle": name,
                    "model": "qwen3.5-9b",
                    "config": "live",
                    "prompt": "v1",
                    "commit": "abc1234",
                    "sampling_sent": {"temperature": 0.0, "max_tokens": 1024, "seed": 0},
                    "index": {"content_id": "idx111"},
                }
            )
        )
    write_csv(
        folder / "paired_comparison_v2.csv",
        [
            {
                "a_bundle": OTHER_BUNDLE,
                "b_bundle": BUNDLE,
                "measure": "correct",
                "n": "12",
                "mean_a": "0.83",
                "mean_b": "0.92",
                "diff_b_minus_a": "0.08",
                "lo": "0.01",
                "hi": "0.15",
                "verdict": "b better",
            }
        ],
    )
    latency = {
        "summary": {
            "n": 20,
            "client_first_ms": {"p50": {"n": 20, "value": 1275}, "p95": {"n": 20, "value": 1648}},
            "client_total_ms": {"p50": {"n": 20, "value": 6782}, "p95": {"n": 20, "value": 12667}},
        }
    }
    (folder / "latency").mkdir()
    (folder / "latency" / "stream.json").write_text(json.dumps(latency))


def write_index_info(tmp, catalogue):
    from robodocs.indexing.build.manifest import SourceRecord

    sources = {
        key: SourceRecord.of(catalogue[key], "0123456789abcdef", 1).model_dump()
        for key in ("ros2", "rclpy-jazzy-api")
    }
    info = {
        "built": "2026-11-20 10:00",
        "embed_model": "Qwen/Qwen3-Embedding-0.6B",
        "sources": sources,
    }
    (tmp / "data").mkdir()
    (tmp / "data" / "index_info.json").write_text(json.dumps(info))


def make_settings(mode, tmp):
    from robodocs.config import Settings

    big = 1_000_000
    auth = {"auth_mode": mode, "login_attempts_per_min": big}
    server = {}
    if mode == "accounts":
        key = base64.urlsafe_b64encode(os.urandom(32)).decode()
        auth.update(secret_key=key, cookie_secure=False)
    else:
        server["access_code"] = os.environ["E2E_ACCESS_CODE"]
    return Settings.load(
        env_file=None,
        paths={"data": tmp / "data", "app_db": str(tmp / "app.db")},
        results={"registry": tmp / "results" / "registry.csv", "summary_bundle": BUNDLE},
        logging={"query_log": tmp / "queries.jsonl", "request_log": tmp / "server.log"},
        limits={"rate_limit_per_min": big, "ask_rate_burst": big, "ask_rate_per_min": big},
        auth=auth,
        server=server,
    )


def create_users(settings):
    from robodocs.server.common.state import AccountStore
    from robodocs.server.users.service import UserService
    from robodocs.storage.sql import migrate

    store = AccountStore(settings)
    with store.engine.connect() as connection:
        migrate.upgrade(connection)
    with store.scope() as db:
        for name in USERS:
            UserService(db, store.hasher).create_user(name, PASSWORD)
    with store.scope() as db:
        UserService(db, store.hasher).bootstrap_admin(ADMIN, PASSWORD)
    return store


def main(app_port, llm_port, mode, site=None):
    import robodocs.__main__ as runner
    from robodocs.config.data import PathSettings
    from robodocs.indexing.sources.catalogue import load_catalogue
    from robodocs.llm import catalog
    from robodocs.main import create_app
    from robodocs.server.common import state
    from robodocs.server.results import bundles

    tmp = Path(tempfile.mkdtemp(prefix="rag-e2e-"))
    (tmp / "frontend").mkdir()
    (tmp / "frontend" / "dist").symlink_to(Path(site).resolve())
    PathSettings.root = tmp
    bundles.SUMMARY_LATENCY_FILE = "latency/stream.json"
    catalog.MODELS_CACHE_S = 0
    state.LLM_CHECK_CACHE_S = 0

    catalogue = load_catalogue()
    write_index_info(tmp, catalogue)
    write_results(tmp / "results")
    settings = make_settings(mode, tmp)
    settings = settings.model_copy(
        update={
            "llm": settings.llm.model_copy(
                update={"url": f"http://127.0.0.1:{llm_port}/v1/chat/completions"}
            )
        }
    )
    store = create_users(settings) if mode == "accounts" else None
    app = create_app(settings, engine_factory=lambda: StubEngine(catalogue), accounts=store)
    llm = ThreadingHTTPServer(("127.0.0.1", llm_port), StandInLLM)
    threading.Thread(target=llm.serve_forever, daemon=True).start()
    print(f"e2e stand-in server ({mode}) on http://127.0.0.1:{app_port}", flush=True)
    uvicorn.Server(runner.config(app, "127.0.0.1", app_port)).run()


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], *sys.argv[4:5])
