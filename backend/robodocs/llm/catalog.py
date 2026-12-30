"""The chat models that the model servers offer, for the model picker."""

import json
import threading
import time
import urllib.request

from robodocs import logs as obs
from robodocs.config import get_settings

HEALTH_TIMEOUT_S = 3
MODELS_CACHE_S = 10

_cache = {"at": 0.0, "models": []}
_lock = threading.Lock()


def _list_endpoint(chat_url):
    url = chat_url.rsplit("/chat/completions", 1)[0] + "/models"
    key = get_settings().llm.api_key.get_secret_value()
    headers = {"Authorization": "Bearer " + key} if key else {}
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers=headers), timeout=HEALTH_TIMEOUT_S
        ) as r:
            data = json.load(r)["data"]
        return [
            {"model": m.get("root") or m["id"], "served": m["id"], "url": chat_url} for m in data
        ]
    except (OSError, ValueError, KeyError, TypeError) as e:
        obs.log("models_endpoint_failed", error=type(e).__name__)
        return []


def running():
    with _lock:
        if time.time() - _cache["at"] > MODELS_CACHE_S:
            found = {}
            for chat_url in map(str, get_settings().llm.all_endpoints):
                for m in _list_endpoint(chat_url):
                    found.setdefault(m["model"], m)
            _cache.update(at=time.time(), models=list(found.values()))
        return _cache["models"]


def find(model):
    return next((m for m in running() if m["model"] == model), None)


def default():
    llm = get_settings().llm
    return next((m["model"] for m in running() if m["url"] == str(llm.url)), llm.real_name)


def public():
    return {"default": default(), "running": [m["model"] for m in running()]}
