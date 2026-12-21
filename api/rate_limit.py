"""Per-user sliding-window & daily chat rate limiter (in-memory, single process only)."""
from collections import defaultdict, deque
from datetime import datetime, timezone
import threading
import time


class SlidingWindowRateLimiter:
    """Thread-safe per-user requests limiter (per-minute and per-UTC-day).

    Note: In-memory state applies to a single server process only.
    """

    def __init__(self, per_minute: int = 10, per_day: int = 100, clock=None):
        self.per_minute = max(1, int(per_minute))
        self.per_day = max(1, int(per_day))
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._minute_hits: dict[str, deque[float]] = defaultdict(deque)
        self._daily_counts: dict[str, tuple[str, int]] = {}

    def check(self, user_id: str) -> tuple[bool, int, str]:
        """Return (allowed, retry_after_seconds, reason)."""
        with self._lock:
            now = self._clock()
            hits = self._minute_hits[user_id]
            cutoff = now - 60.0
            while hits and hits[0] <= cutoff:
                hits.popleft()

            if len(hits) >= self.per_minute:
                retry_after = max(1, int(60.0 - (now - hits[0])) + 1)
                return False, retry_after, "Too many chat messages per minute. Please wait a moment."

            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            day_str, count = self._daily_counts.get(user_id, (today, 0))
            if day_str != today:
                count = 0

            if count >= self.per_day:
                utc_now = datetime.now(timezone.utc)
                seconds_left = max(
                    60,
                    86400 - (utc_now.hour * 3600 + utc_now.minute * 60 + utc_now.second),
                )
                return False, seconds_left, "Daily chat limit reached. Try again tomorrow."

            hits.append(now)
            self._daily_counts[user_id] = (today, count + 1)
            return True, 0, ""

    def reset(self) -> None:
        with self._lock:
            self._minute_hits.clear()
            self._daily_counts.clear()
