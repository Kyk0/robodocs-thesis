"""Token bucket that limits how fast a client can ask questions."""

import math
import threading
import time

from robodocs.config import get_settings
from robodocs.rag.checks import guard

MAX_TRACKED_CLIENTS = 10_000


class RateLimited(guard.Rejected):
    def __init__(self, wait_s):
        super().__init__(429, f"too many questions at once; try again in {wait_s} s")
        self.headers = [("Retry-After", str(wait_s))]


class TokenBucket:
    def __init__(self, burst=None, per_min=None):
        self.burst = get_settings().limits.ask_rate_burst if burst is None else burst
        self.per_s = (get_settings().limits.ask_rate_per_min if per_min is None else per_min) / 60
        self.buckets = {}
        self.lock = threading.Lock()

    def check(self, key, now=None):
        if key is None or self.burst <= 0 or self.per_s <= 0:
            return
        now = time.monotonic() if now is None else now
        with self.lock:
            tokens = self._tokens(key, now)
            if tokens < 1:
                self.buckets[key] = (tokens, now)
                raise RateLimited(math.ceil((1 - tokens) / self.per_s))
            self.buckets[key] = (tokens - 1, now)
            if len(self.buckets) > MAX_TRACKED_CLIENTS:
                for k in [k for k in self.buckets if self._tokens(k, now) >= self.burst]:
                    del self.buckets[k]

    def _tokens(self, key, now):
        tokens, at = self.buckets.get(key, (self.burst, now))
        return min(self.burst, tokens + (now - at) * self.per_s)
