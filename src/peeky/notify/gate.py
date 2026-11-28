"""One hint bubble at a time, shown for 4 s, with a 30 s cooldown per kind (M7.1).

The cooldown starts when the bubble appears, not when the condition first becomes
true. While a bubble is open, nothing else starts. ``low``, ``temp`` and ``throttle``
may show again 30 s after they appeared, for as long as the condition holds.
Lasting states (``presentmon``, ``fullscreen``, ``vsync``) show once; they show again
only after the condition was false or the target changed.
``playtime`` shows once per target stint: a name change (including to ``None``)
allows it again, staying over the limit does not.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

VISIBLE_S = 4.0
COOLDOWN_S = 30.0
STATE_KINDS = frozenset({"presentmon", "fullscreen", "vsync"})


class HintGate:
    """Decides which kind, if any, is on screen at ``now``."""

    def __init__(self) -> None:
        self._visible: str | None = None
        self._opened_at: float | None = None
        self._last_shown: dict[str, float] = {}
        self._target: str | None = None
        self._playtime_used = False
        self._states_used: set[str] = set()

    @property
    def opened_at(self) -> float | None:
        """Clock time the current bubble appeared, or ``None`` when nothing is showing."""
        return self._opened_at

    def consider(
        self,
        now: float,
        kinds: Sequence[str],
        *,
        target: str | None = None,
        enabled: Collection[str] | None = None,
    ) -> str | None:
        """Close an expired bubble, then maybe open the first kind that may show.

        ``kinds`` is the priority order of conditions that are true right now.
        ``enabled`` limits which kinds the switches allow; ``None`` allows every kind.
        A bubble that is still inside its 4 s stays up even when its condition is gone.
        Returns the kind on screen, or ``None``.
        """
        if target != self._target:
            self._target = target
            self._playtime_used = False
            self._states_used.clear()
        # A lasting state that is over may show again the next time it starts.
        self._states_used.intersection_update(kinds)
        self._close_if_expired(now)
        if enabled is not None and self._visible is not None and self._visible not in enabled:
            self._visible = None
            self._opened_at = None
        if self._visible is not None:
            return self._visible
        allowed = None if enabled is None else set(enabled)
        for kind in kinds:
            if allowed is not None and kind not in allowed:
                continue
            if not self._may_open(kind, now, target):
                continue
            self._visible = kind
            self._opened_at = now
            self._last_shown[kind] = now
            if kind == "playtime":
                self._playtime_used = True
            if kind in STATE_KINDS:
                self._states_used.add(kind)
            return kind
        return None

    def _close_if_expired(self, now: float) -> None:
        if self._opened_at is None or self._visible is None:
            return
        if now - self._opened_at >= VISIBLE_S:
            self._visible = None
            self._opened_at = None

    def _may_open(self, kind: str, now: float, target: str | None) -> bool:
        if kind == "playtime":
            return target is not None and not self._playtime_used
        if kind in STATE_KINDS:
            return kind not in self._states_used
        last = self._last_shown.get(kind)
        return last is None or now - last >= COOLDOWN_S
