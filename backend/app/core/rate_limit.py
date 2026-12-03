"""In-memory sliding-window rate limiting.

Good for a single backend process. With several replicas, move the counters to a shared
store (e.g. Redis) — the dependency interface stays the same.
"""
import time
from collections import defaultdict, deque
from collections.abc import Callable
from threading import Lock

from fastapi import Request

from app.core.config import settings
from app.core.errors import AppError


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def hit(self, key: str, limit: int, window_s: float) -> float | None:
        """Register a hit. Returns None if allowed, else seconds until a slot frees up."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= now - window_s:
                q.popleft()
            if len(q) >= limit:
                return max(0.0, q[0] + window_s - now)
            q.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    if settings.trust_proxy_headers:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(bucket: str, limit: Callable[[], int], window_s: float) -> Callable:
    """FastAPI dependency factory. `limit` is a callable so settings can change in tests."""

    def dependency(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return
        retry = limiter.hit(f"{bucket}:{client_ip(request)}", limit(), window_s)
        if retry is not None:
            raise AppError(429, "rate_limited", "Too many requests, please slow down",
                           {"retry_after_s": round(retry, 1)}, headers={"Retry-After": str(int(retry) + 1)})

    return dependency
