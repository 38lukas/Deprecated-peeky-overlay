"""System readings via psutil and pywin32 (M1.2): CPU load, RAM, foreground process.

Every reader returns ``None`` for a value it cannot get, never an invented 0.
"""

from __future__ import annotations

from dataclasses import dataclass

import psutil
import win32gui
import win32process
from loguru import logger

_BYTES_PER_GB = 1024**3


@dataclass(frozen=True, slots=True)
class ForegroundProcess:
    """Process that owns the current foreground window. ``name`` is ``None`` if unreadable.

    ``hwnd`` is the foreground window's handle (M4.5: the overlay follows its monitor);
    ``None`` where it is not known (tests, hand-made values).
    """

    pid: int
    name: str | None
    hwnd: int | None = None


def bytes_to_gb(value: float | None) -> float | None:
    """Convert bytes to GB (1024³). ``None`` stays ``None``."""
    if value is None:
        return None
    return value / _BYTES_PER_GB


class PsutilSensors:
    """CPU load and RAM via psutil.

    ``psutil.cpu_percent(interval=None)`` measures since its previous call, and the very
    first call always returns a meaningless 0.0. The constructor makes that throwaway
    call, so every later ``cpu_load_percent()`` is a real measurement.
    """

    def __init__(self) -> None:
        try:
            psutil.cpu_percent(interval=None)
        except Exception:  # noqa: BLE001 - a broken psutil must not stop the overlay
            logger.exception("psutil.cpu_percent failed while priming")

    def cpu_load_percent(self) -> float | None:
        """Total CPU load in percent since the previous call, or ``None``."""
        try:
            value = psutil.cpu_percent(interval=None)
        except Exception:  # noqa: BLE001
            logger.exception("psutil.cpu_percent failed")
            return None
        return float(value)

    def ram_gb(self) -> tuple[float | None, float | None]:
        """Return (used, total) RAM in GB. Used = total − available, as in Task Manager."""
        try:
            memory = psutil.virtual_memory()
        except Exception:  # noqa: BLE001
            logger.exception("psutil.virtual_memory failed")
            return None, None
        return bytes_to_gb(memory.total - memory.available), bytes_to_gb(memory.total)


def foreground_process() -> ForegroundProcess | None:
    """Return the process of the current foreground window, or ``None`` if there is none."""
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None
        _thread_id, pid = win32process.GetWindowThreadProcessId(hwnd)
    except Exception:  # noqa: BLE001 - pywin32 raises pywintypes.error
        logger.debug("Could not read foreground window")
        return None
    if pid <= 0:
        return None
    try:
        name: str | None = psutil.Process(pid).name()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        name = None
    return ForegroundProcess(pid=pid, name=name, hwnd=int(hwnd))
