"""Sliding-window rate limiter with Redis backend and thread-safe in-memory fallback."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, Optional, Tuple


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter (Redis sorted-set or in-memory deque)."""

    def __init__(
        self,
        max_requests: int = 100,
        window_seconds: int = 60,
        redis_client: Optional[Any] = None,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.redis_client = redis_client
        self._windows: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> Tuple[bool, int]:
        """Returns ``(allowed, retry_after_seconds)`` for ``key``."""
        now = time.time()
        if self.redis_client is not None:
            try:
                rkey = f"rl:{key}"
                pipe = self.redis_client.pipeline()
                pipe.zremrangebyscore(rkey, 0, now - self.window_seconds)
                pipe.zcard(rkey)
                pipe.zadd(rkey, {str(now): now})
                pipe.expire(rkey, self.window_seconds)
                _, count, _, _ = pipe.execute()
                if count >= self.max_requests:
                    return False, self.window_seconds
                return True, 0
            except Exception:
                pass

        with self._lock:
            q = self._windows[key]
            cutoff = now - self.window_seconds
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])) + 1)
                return False, retry_after
            q.append(now)
            return True, 0
