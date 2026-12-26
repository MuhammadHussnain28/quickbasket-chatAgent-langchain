"""Limits per customer ID: how many messages, and how many wrong logins (G15, G16)."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

WINDOW_SECONDS = 600  # 10 minutes
MAX_WRONG_LOGINS = 5


def _recent(times: list[float], now: float) -> list[float]:
    """Keep only the times of the last 10 minutes."""
    return [moment for moment in times if now - moment < WINDOW_SECONDS]


class MessageLimit:
    """Allows each customer a number of messages in 10 minutes (G15)."""

    def __init__(self, limit: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._limit = limit
        self._clock = clock
        self._sent: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, customer_id: str) -> bool:
        """Count one message. Return False, without counting, when the limit is reached."""
        with self._lock:
            now = self._clock()
            sent = _recent(self._sent.get(customer_id, []), now)
            allowed = len(sent) < self._limit
            self._sent[customer_id] = [*sent, now] if allowed else sent
            return allowed


class LoginLock:
    """Locks a customer ID for 10 minutes after 5 wrong logins (G16)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._wrong: dict[str, list[float]] = {}
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    def check(self, customer_id: str, is_right: bool) -> str:
        """Count one login try and return 'ok', 'wrong' or 'locked'.

        Everything happens in one step, so many tries at once cannot get around the count.
        """
        with self._lock:
            now = self._clock()
            self._forget_old(now)
            if customer_id in self._locked_until:
                return "locked"
            if is_right:
                self._wrong.pop(customer_id, None)
                return "ok"
            wrong = [*self._wrong.get(customer_id, []), now]
            if len(wrong) >= MAX_WRONG_LOGINS:
                self._locked_until[customer_id] = now + WINDOW_SECONDS
                self._wrong.pop(customer_id, None)
            else:
                self._wrong[customer_id] = wrong
            return "wrong"

    def _forget_old(self, now: float) -> None:
        """Remove old entries, so that invented IDs cannot fill the memory."""
        self._locked_until = {k: end for k, end in self._locked_until.items() if end > now}
        recent = {k: _recent(times, now) for k, times in self._wrong.items()}
        self._wrong = {k: times for k, times in recent.items() if times}
