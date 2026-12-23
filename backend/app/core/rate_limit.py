"""In-process sliding-window rate limiter (single-instance deployments)."""
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request

from .config import get_settings
from .errors import RateLimited

_hits: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def rate_limit(request: Request) -> None:
    limit = get_settings().rate_limit_per_minute
    if limit <= 0:
        return
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _lock:
        window = _hits[key]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= limit:
            raise RateLimited("Too many requests; try again shortly")
        window.append(now)
