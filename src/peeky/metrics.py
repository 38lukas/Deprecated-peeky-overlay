"""FPS, 1%-low, and session summary calculations.

Pure module: no Qt, no PresentMon, no pythonnet. Every metric is a testable function.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SensorSnapshot:
    """One reading of all hardware sensors.

    Missing values are ``None``, never an invented 0. Units are part of the field names.
    ``timestamp`` is ``time.monotonic()`` seconds of the reading; ``None`` means nothing
    has been measured yet.
    """

    cpu_load_percent: float | None = None
    cpu_temp_c: float | None = None
    gpu_name: str | None = None
    gpu_load_percent: float | None = None
    gpu_temp_c: float | None = None
    gpu_clock_mhz: float | None = None
    vram_used_gb: float | None = None
    vram_total_gb: float | None = None
    ram_used_gb: float | None = None
    ram_total_gb: float | None = None
    timestamp: float | None = None
