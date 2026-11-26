"""Fixed-capacity ring buffer (M2.1).

The PresentMon reader thread appends one entry per frame; the UI timer reads the
newest entries 20 times per second. A lock keeps both sides consistent, and
``latest()`` returns a copy, so the reader can never change data the UI is using.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable


class RingBuffer[T]:
    """Keeps the newest ``capacity`` items; appending to a full buffer drops the oldest."""

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError(f"capacity must be at least 1, got {capacity}")
        self._capacity = capacity
        self._items: list[T | None] = [None] * capacity
        self._next = 0  # index the next item is written to
        self._size = 0
        self._lock = threading.Lock()

    @property
    def capacity(self) -> int:
        return self._capacity

    def __len__(self) -> int:
        with self._lock:
            return self._size

    def append(self, item: T) -> None:
        with self._lock:
            self._append(item)

    def extend(self, items: Iterable[T]) -> None:
        """Append several items under one lock (e.g. a burst of lines from the pipe)."""
        with self._lock:
            for item in items:
                self._append(item)

    def clear(self) -> None:
        """Drop everything, e.g. when the target process changes (M2.6)."""
        with self._lock:
            self._items = [None] * self._capacity
            self._next = 0
            self._size = 0

    def latest(self, n: int | None = None) -> list[T]:
        """The newest ``n`` items (all if ``None``), oldest first, as a new list."""
        with self._lock:
            count = self._size if n is None else max(0, min(n, self._size))
            start = (self._next - count) % self._capacity
            end = start + count
            if end <= self._capacity:
                items = self._items[start:end]
            else:
                items = self._items[start:] + self._items[: end - self._capacity]
        return items  # type: ignore[return-value]  # filled slots only, never None

    def _append(self, item: T) -> None:
        self._items[self._next] = item
        self._next = (self._next + 1) % self._capacity
        if self._size < self._capacity:
            self._size += 1
