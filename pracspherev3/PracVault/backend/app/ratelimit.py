"""In-memory sliding-window limiter (single process; see docs/security.md for limits)."""
import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindow:
    def __init__(self) -> None:
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, key: str, window: float) -> deque:
        q = self._hits[key]
        cutoff = time.monotonic() - window
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def count(self, key: str, window: float) -> int:
        with self._lock:
            return len(self._prune(key, window))

    def add(self, key: str, window: float) -> int:
        with self._lock:
            q = self._prune(key, window)
            q.append(time.monotonic())
            return len(q)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindow()
