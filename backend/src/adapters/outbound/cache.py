"""In-memory rate limiter & quota adapter (Redis-compatible contract for production)."""
import time
from collections import defaultdict
from threading import Lock
from typing import Dict, List


class InMemoryRateLimiterAdapter:
    """Thread-safe sliding-window rate limiter & daily quota tracker."""

    def __init__(self) -> None:
        self._failures: Dict[str, List[float]] = defaultdict(list)
        self._quotas: Dict[str, List[float]] = defaultdict(list)
        self._lock = Lock()

    def is_locked(self, key: str, max_attempts: int, window_seconds: int) -> bool:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            recent = [t for t in self._failures[key] if t > cutoff]
            self._failures[key] = recent
            return len(recent) >= max_attempts

    def record_failure(self, key: str, window_seconds: int) -> None:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            self._failures[key] = [t for t in self._failures[key] if t > cutoff]
            self._failures[key].append(now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def allow_quota(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            recent = [t for t in self._quotas[key] if t > cutoff]
            if len(recent) >= limit:
                self._quotas[key] = recent
                return False
            recent.append(now)
            self._quotas[key] = recent
            return True

    def reset_all(self) -> None:
        with self._lock:
            self._failures.clear()
            self._quotas.clear()
