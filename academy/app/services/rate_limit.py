import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float, sweep_every: int = 128) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self.sweep_every = max(1, int(sweep_every))
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._calls = 0

    def check(self, key: str) -> bool:
        now = time.monotonic()
        self._calls += 1
        if self._calls >= self.sweep_every:
            self.sweep(now)
        hits = self._hits[key]
        cutoff = now - self.window_seconds
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def sweep(self, now: float | None = None) -> int:
        if now is None:
            now = time.monotonic()
        cutoff = now - self.window_seconds
        self._calls = 0
        expired = [key for key, hits in self._hits.items() if not hits or hits[-1] <= cutoff]
        for key in expired:
            del self._hits[key]
        return len(expired)
