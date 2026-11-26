"""Which process and which swap chain Peeky measures (M2.6). Pure: no Windows calls.

- ``TargetSelector``: the target follows the foreground window, but windows that are
  never games (desktop, taskbar, Peeky itself) keep the previous target. A pinned
  process name overrides the foreground entirely.
- ``SwapChainPicker``: a process can present on several swap chains (e.g. game and
  launcher overlay); the one with the most frames in the last second wins.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from peeky.sensors.system import ForegroundProcess

EXCLUDED_PROCESSES = frozenset(
    name.lower()
    for name in (
        "dwm.exe",
        "csrss.exe",
        "explorer.exe",
        "ApplicationFrameHost.exe",
        "TextInputHost.exe",
        "ShellExperienceHost.exe",
        "Peeky.exe",
    )
)


@dataclass(frozen=True, slots=True)
class Target:
    pid: int
    name: str | None


def is_playable(process: ForegroundProcess | None, own_pid: int) -> bool:
    """Could this foreground process be a game? Unknown names (no access) count as yes."""
    if process is None or process.pid == own_pid:
        return False
    return process.name is None or process.name.lower() not in EXCLUDED_PROCESSES


class TargetSelector:
    """Decides the target process. Not thread-safe; the router serialises calls."""

    def __init__(self, own_pid: int, pinned_name: str | None = None) -> None:
        self._own_pid = own_pid
        self._pinned = pinned_name.lower() if pinned_name else None
        self.target: Target | None = None

    @property
    def pinned(self) -> bool:
        return self._pinned is not None

    def on_foreground(self, process: ForegroundProcess | None) -> bool:
        """Feed the current foreground process. Returns ``True`` if the target changed."""
        if self._pinned is not None or not is_playable(process, self._own_pid):
            return False
        assert process is not None
        if self.target is not None and self.target.pid == process.pid:
            return False
        self.target = Target(process.pid, process.name)
        return True

    def accept_row(self, application: str, process_id: int) -> tuple[bool, bool]:
        """Is this PresentMon row from the target? Returns ``(accepted, target_changed)``.

        With a pinned name, rows pick the process: a new PID with that name (game
        restarted) becomes the target.
        """
        if self._pinned is not None:
            if application.lower() != self._pinned:
                return False, False
            if self.target is not None and self.target.pid == process_id:
                return True, False
            self.target = Target(process_id, application)
            return True, True
        return self.target is not None and self.target.pid == process_id, False


class SwapChainPicker:
    """Tracks frames per swap chain over the last second and picks the busiest one.

    Uses PresentMon's own timestamps, so bursts in the pipe do not matter. A switch
    needs strictly more frames than the current swap chain, which avoids flapping.
    """

    WINDOW_S = 1.0
    # Timestamps jumping back this far mean PresentMon restarted with a new clock.
    RESET_JUMP_S = 5.0

    def __init__(self) -> None:
        self._times: dict[str, deque[float]] = {}
        self._newest = float("-inf")
        self.current: str | None = None

    def reset(self) -> None:
        self._times.clear()
        self._newest = float("-inf")
        self.current = None

    def add(self, swap_chain: str, timestamp_s: float) -> bool:
        """Count one frame. Returns ``True`` if the chosen swap chain switched."""
        if timestamp_s < self._newest - self.RESET_JUMP_S:
            self.reset()
        self._newest = max(self._newest, timestamp_s)
        self._times.setdefault(swap_chain, deque()).append(timestamp_s)
        self._prune()

        if self.current is None or self.current not in self._times:
            self.current = swap_chain
            return False
        if swap_chain != self.current and len(self._times[swap_chain]) > len(
            self._times[self.current]
        ):
            self.current = swap_chain
            return True
        return False

    def count(self, swap_chain: str) -> int:
        return len(self._times.get(swap_chain, ()))

    def _prune(self) -> None:
        cutoff = self._newest - self.WINDOW_S
        for key in list(self._times):
            times = self._times[key]
            while times and times[0] < cutoff:
                times.popleft()
            if not times:
                del self._times[key]
