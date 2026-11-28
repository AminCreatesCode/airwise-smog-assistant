"""Rate limiting, request validation, and security headers."""

import re
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

CITY_PATTERN = re.compile(r"[A-Za-z .'-]+")
RATE_LIMIT_WINDOW_SECONDS = 60.0
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def is_valid_city(value: str) -> bool:
    """Return whether a city contains only the supported characters."""
    return bool(CITY_PATTERN.fullmatch(value)) and value.strip() == value


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-client sliding-window limiter."""

    def __init__(
        self,
        limit: int,
        window_seconds: float = RATE_LIMIT_WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = max(1, limit)
        self._window_seconds = window_seconds
        self._clock = clock
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> bool:
        """Record a request if the client remains within its limit."""
        now = self._clock()
        with self._lock:
            requests = self._requests[client_key]
            while requests and now - requests[0] >= self._window_seconds:
                requests.popleft()
            if not requests:
                self._requests.pop(client_key, None)
                requests = self._requests[client_key]
            if len(requests) >= self._limit:
                return False
            requests.append(now)
            return True
