"""Shared FastAPI dependencies (authentication and rate limiting) for BhashaGuard."""

from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import Header, HTTPException, Request, status

from backend.config import settings


def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> None:
    """Enforce BHASHAGUARD_API_KEY when configured.

    - If ``BHASHAGUARD_API_KEY`` is unset/empty, local demo mode remains open.
    - If configured, clients must pass a matching ``X-API-Key`` header or
      ``Authorization: Bearer <key>`` token (constant-time comparison).
    """
    expected = settings.bhashaguard_api_key.strip()
    if not expected:
        return

    provided = (x_api_key or "").strip()
    if not provided and authorization:
        parts = authorization.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            provided = parts[1].strip()

    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key. Provide X-API-Key or Authorization: Bearer <key>.",
            headers={"WWW-Authenticate": "Bearer"},
        )


class SlidingWindowRateLimiter:
    """Simple thread-safe in-memory per-IP sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def check(self, key: str, limit: int, window_seconds: float = 60.0) -> None:
        if limit <= 0:
            return
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if len(self._buckets) > 1024:
                stale_keys = [
                    k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff
                ]
                for k in stale_keys:
                    del self._buckets[k]
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_seconds - (now - q[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded ({limit} requests per {int(window_seconds)}s). Please retry shortly.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)


rate_limiter = SlidingWindowRateLimiter()


def rate_limit_paid_endpoints(request: Request) -> None:
    """Apply basic per-IP rate limiting to endpoints that can trigger paid LLM calls."""
    client_host = request.client.host if request.client and request.client.host else "unknown"
    rate_limiter.check(client_host, limit=settings.rate_limit_per_minute, window_seconds=60.0)
