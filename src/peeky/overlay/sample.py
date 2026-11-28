"""Deterministic preview data for the appearance tab (M8.7). No Qt.

``sample_frame`` is a pure function of time: the same ``t_s`` always returns the
same frame. FPS is a sine around 100 and stays between 40 and 160. About every
four seconds the frame that contains that mark is a stutter (over 50 ms); the
other points stay at ``1000 / fps``.

Every value the tile can show is filled, so the preview has no "—" a real
overlay would not have. 1%-low ratio, temperatures and stutters per minute move
slowly across the default colour thresholds, so good, warn and bad all appear.
``sample_snapshot`` and ``sample_stats`` turn a frame into the inputs of
``overlay_text``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from peeky.metrics import BoundState, SensorSnapshot
from peeky.overlay.text import FrameStats

_HISTORY = 60
_STUTTER_PERIOD_S = 4.0
_STUTTER_MS = 80.0
PREVIEW_GPU_NAME = "Vorschau-GPU"


@dataclass(frozen=True, slots=True)
class SampleFrame:
    process: str
    fps: float
    one_percent_low: float
    point_one_percent_low: float
    stutters_per_minute: int
    bound: BoundState
    pc_latency_ms: float
    gpu_temp_c: float
    gpu_load_percent: float
    gpu_clock_mhz: float
    cpu_temp_c: float
    cpu_load_percent: float
    vram_used_gb: float
    vram_total_gb: float
    ram_used_gb: float
    ram_total_gb: float
    frametimes_ms: tuple[float, ...]
    stutters: tuple[bool, ...]


def sample_frame(t_s: float) -> SampleFrame:
    """One preview frame at ``t_s`` seconds. No clock and no ``random``."""
    fps = 100.0 + 50.0 * math.sin(t_s)
    frame_s = 1.0 / fps
    nominal_ms = 1000.0 / fps
    frametimes: list[float] = []
    flags: list[bool] = []
    # Newest frame ends at t_s. A stutter is the frame whose interval contains a
    # multiple of four seconds, so the spike is in the 60-frame window only then.
    for index in range(_HISTORY):
        end = t_s - (_HISTORY - 1 - index) * frame_s
        if _interval_has_mark(end - frame_s, end, _STUTTER_PERIOD_S):
            frametimes.append(_STUTTER_MS)
            flags.append(True)
        else:
            frametimes.append(nominal_ms)
            flags.append(False)
    # 1%-low / FPS between 0.40 and 0.90: crosses the 50 % and 75 % defaults.
    low_ratio = 0.65 + 0.25 * math.sin(t_s / 3.3)
    if fps < 80:
        bound = BoundState.GPU
    elif fps > 130:
        bound = BoundState.CPU
    else:
        bound = BoundState.BALANCED
    return SampleFrame(
        process="Vorschau.exe",
        fps=fps,
        one_percent_low=fps * low_ratio,
        point_one_percent_low=fps * low_ratio * 0.8,
        # 0..14 per minute: crosses yellow (3) and red (10).
        stutters_per_minute=round(7.0 + 7.0 * math.sin(t_s / 4.0)),
        bound=bound,
        pc_latency_ms=2.0 * nominal_ms + 6.0,
        # GPU 62..86 °C and CPU 61..89 °C: cross yellow 80/85 and red 83/(90 almost).
        gpu_temp_c=74.0 + 12.0 * math.sin(t_s / 7.0),
        gpu_load_percent=80.0 + 18.0 * math.sin(t_s / 2.0),
        gpu_clock_mhz=2550.0 + 150.0 * math.sin(t_s / 2.5),
        cpu_temp_c=75.0 + 14.0 * math.sin(t_s / 6.0 + 1.0),
        cpu_load_percent=40.0 + 6.0 * math.sin(t_s / 5),
        vram_used_gb=7.0 + 1.5 * math.sin(t_s / 9.0),
        vram_total_gb=12.0,
        ram_used_gb=14.0 + 2.0 * math.sin(t_s / 11.0),
        ram_total_gb=32.0,
        frametimes_ms=tuple(frametimes),
        stutters=tuple(flags),
    )


def sample_snapshot(frame: SampleFrame) -> SensorSnapshot:
    """Sensor values of ``frame``. No timestamp, so the tile never treats it as stale."""
    return SensorSnapshot(
        cpu_load_percent=frame.cpu_load_percent,
        cpu_temp_c=frame.cpu_temp_c,
        gpu_name=PREVIEW_GPU_NAME,
        gpu_load_percent=frame.gpu_load_percent,
        gpu_temp_c=frame.gpu_temp_c,
        gpu_clock_mhz=frame.gpu_clock_mhz,
        vram_used_gb=frame.vram_used_gb,
        vram_total_gb=frame.vram_total_gb,
        ram_used_gb=frame.ram_used_gb,
        ram_total_gb=frame.ram_total_gb,
    )


def sample_stats(frame: SampleFrame) -> FrameStats:
    """Frame values of ``frame`` besides the FPS."""
    return FrameStats(
        one_percent_low=frame.one_percent_low,
        point_one_percent_low=frame.point_one_percent_low,
        stutters_per_minute=frame.stutters_per_minute,
        bound=frame.bound,
        pc_latency_ms=frame.pc_latency_ms,
    )


def _interval_has_mark(start: float, end: float, period: float) -> bool:
    """True when ``(start, end]`` contains a multiple of ``period``."""
    mark = (math.floor(start / period) + 1) * period
    return mark <= end
