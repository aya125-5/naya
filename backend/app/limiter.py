import os
import time
from collections import defaultdict, deque

from fastapi import HTTPException


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, default)))
    except (TypeError, ValueError):
        return default


class SimpleRateLimiter:
    """In-memory sliding-window limiter (per key). Fine for a single worker."""

    def __init__(self, max_requests: int = 15, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(deque)
        self._last_cleanup = time.time()

    def check(self, key: str):
        now = time.time()
        window_start = now - self.window_seconds
        q = self.requests[key]
        while q and q[0] <= window_start:
            q.popleft()
        if len(q) >= self.max_requests:
            raise HTTPException(
                status_code=429,
                detail="عدد الطلبات كبير جدًا في وقت قصير. يرجى الانتظار دقيقة والمحاولة مرة أخرى. / Too many requests. Please wait a minute before trying again.",
            )
        q.append(now)
        if now - self._last_cleanup > 300:  # drop idle keys so memory does not grow forever
            for k in [k for k, v in self.requests.items() if not v or v[-1] <= window_start]:
                del self.requests[k]
            self._last_cleanup = now


analyze_limiter = SimpleRateLimiter(max_requests=_int_env("ANALYZE_RATE_LIMIT", 10), window_seconds=60)
chat_limiter = SimpleRateLimiter(max_requests=_int_env("CHAT_RATE_LIMIT", 30), window_seconds=60)
