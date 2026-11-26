"""One presented frame as Peeky sees it (M2.1)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FrameSample:
    """One frame from PresentMon.

    ``timestamp_s`` is PresentMon's time of the present in seconds (only differences
    matter). ``frametime_ms`` is the time since the previous present and always > 0;
    the parser (M2.3) drops anything else. Optional columns are ``None`` when the
    PresentMon output does not contain them.
    """

    timestamp_s: float
    frametime_ms: float
    gpu_busy_ms: float | None = None
    sync_interval: int | None = None
    present_mode: str | None = None
    pc_latency_ms: float | None = None
