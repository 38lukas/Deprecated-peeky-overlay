"""How long the current target has been the game (M7.4). No Qt.

The clock runs only while a target name is set. Any change of that name, including
to ``None``, sets it back to zero. The hint is due once, when the elapsed time
reaches ``playtime_minutes``, and not again until the clock returns to zero.
"""

from __future__ import annotations


class PlaytimeClock:
    def __init__(self) -> None:
        self._target: str | None = None
        self._start: float | None = None
        self._shown = False

    def set_target(self, name: str | None, now: float) -> None:
        if name == self._target:
            return
        self._target = name
        self._start = None if name is None else now
        self._shown = False

    def due(self, now: float, minutes: int, enabled: bool) -> bool:
        """``True`` once the limit is reached and this stint has not hinted yet."""
        if not enabled or self._shown or self._start is None:
            return False
        return now - self._start >= minutes * 60

    def mark_shown(self) -> None:
        """The bubble appeared. Further ticks of this stint do not ask again."""
        self._shown = True
