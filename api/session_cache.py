"""Bounded LRU + TTL cache for MovieAgent sessions."""
from collections import OrderedDict
import threading
import time
from typing import Generic, TypeVar

T = TypeVar("T")


class AgentSessionCache(Generic[T]):
    """Thread-safe in-memory LRU cache with per-entry TTL expiry."""

    def __init__(self, max_size: int = 100, ttl_seconds: int = 1800, clock=None):
        self.max_size = max(1, int(max_size))
        self.ttl_seconds = max(1, int(ttl_seconds))
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._entries: OrderedDict[str, tuple[T, float]] = OrderedDict()

    def _purge_expired(self, now: float) -> None:
        expired = [k for k, (_, exp) in self._entries.items() if exp <= now]
        for k in expired:
            del self._entries[k]

    def get(self, key: str) -> T | None:
        with self._lock:
            now = self._clock()
            self._purge_expired(now)
            item = self._entries.get(key)
            if item is None:
                return None
            val, _ = item
            self._entries.move_to_end(key)
            self._entries[key] = (val, now + self.ttl_seconds)
            return val

    def set(self, key: str, value: T) -> None:
        with self._lock:
            now = self._clock()
            self._purge_expired(now)
            if key in self._entries:
                self._entries.move_to_end(key)
            self._entries[key] = (value, now + self.ttl_seconds)
            while len(self._entries) > self.max_size:
                self._entries.popitem(last=False)

    def delete(self, key: str) -> None:
        with self._lock:
            self._entries.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def __len__(self) -> int:
        with self._lock:
            self._purge_expired(self._clock())
            return len(self._entries)

    def __contains__(self, key: str) -> bool:
        return self.get(key) is not None
