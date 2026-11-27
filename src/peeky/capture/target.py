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
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # only the type; importing sensors.system would pull in pywin32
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

    # With a pinned name, another process of that name only takes over after the
    # current one sent no frame for this long (launcher + game with the same exe name).
    PINNED_HANDOVER_S = 2.0

    def __init__(self, own_pid: int, pinned_name: str | None = None) -> None:
        self._own_pid = own_pid
        self._pinned = pinned_name.lower() if pinned_name else None
        self._target_last_seen_s: float | None = None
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

    def accept_row(
        self, application: str, process_id: int, timestamp_s: float
    ) -> tuple[bool, bool]:
        """Is this PresentMon row from the target? Returns ``(accepted, target_changed)``.

        Rows count if they come from the target PID or from a process with the target's
        exe name (Chromium GPU process, see below).

        With a pinned name, rows pick the process: another PID with that name becomes the
        target once the current one has been silent for ``PINNED_HANDOVER_S`` (game
        restarted). Two live processes with the same name therefore do not flap.
        """
        if self._pinned is not None:
            if application.lower() != self._pinned:
                return False, False
            if self.target is not None and self.target.pid == process_id:
                self._target_last_seen_s = timestamp_s
                return True, False
            last = self._target_last_seen_s
            if (
                self.target is not None
                and last is not None
                and abs(timestamp_s - last) < self.PINNED_HANDOVER_S
            ):
                return False, False
            self.target = Target(process_id, application)
            self._target_last_seen_s = timestamp_s
            return True, True
        if self.target is None:
            return False, False
        if self.target.pid == process_id:
            return True, False
        # Chromium-based apps (Chrome, Edge, VS Code, Discord, ...) present from a separate
        # GPU process with the same exe name but another PID than the window. Accept it;
        # the swap chain picker then keeps the busiest swap chain.
        same_name = self.target.name is not None and application.lower() == self.target.name.lower()
        return same_name, False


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
        """Count one frame. Returns ``True`` if the router must clear the ring: the chosen
        swap chain switched, or PresentMon's clock jumped back (restart), even when the
        swap chain stays the same, so frames of the old and the new run never mix.
        """
        restarted = timestamp_s < self._newest - self.RESET_JUMP_S
        if restarted:
            self.reset()
        self._newest = max(self._newest, timestamp_s)
        self._times.setdefault(swap_chain, deque()).append(timestamp_s)
        self._prune()

        if self.current is None:
            self.current = swap_chain
            return restarted
        if self.current not in self._times:
            # The old swap chain went silent (e.g. recreated after a loading screen):
            # a switch, so the router clears the ring and frames never mix.
            self.current = swap_chain
            return True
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
