"""Throttling: rate limiter per client and the queue of answers running at once."""

import collections
import threading
import time

from robodocs.config import get_settings
from robodocs.rag.checks.guard import Rejected

LOCAL_ADDRESSES = ("127.0.0.1", "::1")
LOCAL_KEY = "local"


def client_key(peer_ip, forwarded_for):
    if forwarded_for:
        return forwarded_for.split(",")[-1].strip()
    return None if peer_ip in LOCAL_ADDRESSES else peer_ip


def limit_key(user_id, peer_ip, forwarded_for):
    if user_id is not None:
        return f"user:{user_id}"
    return client_key(peer_ip, forwarded_for) or LOCAL_KEY


class RateLimiter:
    def __init__(self, limit=None, window=60.0, what="questions"):
        limit = get_settings().limits.rate_limit_per_min if limit is None else limit
        self.limit, self.window, self.what = limit, window, what
        self.times = collections.defaultdict(collections.deque)
        self.lock = threading.Lock()

    def check(self, key, now=None):
        if key is None or self.limit <= 0:
            return
        now = time.monotonic() if now is None else now
        with self.lock:
            q = self.times[key]
            while q and q[0] <= now - self.window:
                q.popleft()
            if len(q) >= self.limit:
                wait = int(q[0] + self.window - now) + 1
                error = Rejected(
                    429,
                    f"too many {self.what}: at most {self.limit} per minute; try again in {wait} s",
                )
                error.headers = [("Retry-After", str(wait))]
                raise error
            q.append(now)
            if len(self.times) > 10_000:
                for k in [k for k, v in self.times.items() if not v or v[-1] <= now - self.window]:
                    del self.times[k]


class Gate:
    def __init__(self, running=None, waiting=None, wait_s=None):
        limits = get_settings().limits
        running = limits.max_concurrent if running is None else running
        waiting = limits.max_queue if waiting is None else waiting
        wait_s = limits.queue_wait_s if wait_s is None else wait_s
        self.slots = threading.BoundedSemaphore(running)
        self.waiting, self.wait_s = waiting, wait_s
        self.queued = 0
        self.running = 0
        self.lock = threading.Lock()

    def __enter__(self):
        if self.slots.acquire(blocking=False):
            return self._started()
        with self.lock:
            if self.queued >= self.waiting:
                raise Rejected(
                    503, "server busy: too many questions in progress; try again shortly"
                )
            self.queued += 1
        try:
            if not self.slots.acquire(timeout=self.wait_s):
                raise Rejected(
                    503, f"server busy: no free slot within {self.wait_s:.0f} s; try again shortly"
                )
        finally:
            with self.lock:
                self.queued -= 1
        return self._started()

    def _started(self):
        with self.lock:
            self.running += 1
        return self

    def __exit__(self, *exc):
        with self.lock:
            self.running -= 1
        self.slots.release()
