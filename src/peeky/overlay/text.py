"""Text formatting for the overlay (pure, no Qt).

Missing values are shown as "—", never as 0. Numbers use German notation (decimal
comma, space before the unit). The benchmark countdown, the recording status line and
the session summary are built here; the summary numbers come from ``metrics.summarize``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from peeky.metrics import BoundState, SensorSnapshot, Summary, format_session_time

MISSING = "—"

# Values older than this (sensor thread dead or hanging) are shown as missing.
# Three times the default 1 s sensor interval.
STALE_AFTER_S = 3.0


def _number(value: float | None, decimals: int) -> str:
    """German number text; None, NaN and ±inf give "—", and "-0" becomes "0"."""
    if value is None or not math.isfinite(value):
        return MISSING
    text = f"{value:.{decimals}f}"
    if float(text) == 0:
        text = f"{0:.{decimals}f}"
    return text.replace(".", ",")


def _with_unit(value: float | None, decimals: int, unit: str) -> str:
    number = _number(value, decimals)
    return MISSING if number == MISSING else f"{number} {unit}"


def fmt_percent(value: float | None) -> str:
    return _with_unit(value, 0, "%")


def fmt_temp(value: float | None) -> str:
    return _with_unit(value, 0, "°C")


def fmt_mhz(value: float | None) -> str:
    return _with_unit(value, 0, "MHz")


def fmt_gb(value: float | None) -> str:
    return _with_unit(value, 1, "GB")


def fmt_used_total_gb(used: float | None, total: float | None) -> str:
    """ "2,2 / 4,0 GB"; a missing side shows "—", both missing gives just "—"."""
    left, right = _number(used, 1), _number(total, 1)
    if left == MISSING and right == MISSING:
        return MISSING
    return f"{left} / {right} GB"


def _join(*parts: str) -> str:
    """Join values of one row; a row whose values are all missing is a single "—"."""
    if all(part == MISSING for part in parts):
        return MISSING
    return "  ".join(parts)


@dataclass(frozen=True, slots=True)
class OverlayRow:
    label: str
    value: str
    # Stable id for layouts and checkboxes (M4.4); matches the ``MetricToggles`` field
    # names where one exists ("low_1", "cpu", ...), plus "gpu_temp".
    key: str = ""


def fmt_fps(value: float | None) -> str:
    """FPS without unit: whole numbers, one decimal below 10 ("0,5"), "—" if missing."""
    if value is not None and math.isfinite(value) and value < 9.95:
        return _number(value, 1)
    return _number(value, 0)


BOUND_TEXT = {
    BoundState.GPU: "GPU-Limit",
    BoundState.CPU: "CPU-Limit",
    BoundState.BALANCED: "ausgeglichen",
}


def fmt_bound(state: BoundState | None) -> str:
    return MISSING if state is None else BOUND_TEXT[state]


def fmt_per_minute(count: int | None) -> str:
    """Stutters as "3/min"; "—" if missing."""
    return MISSING if count is None else f"{count}/min"


def fmt_ms(value: float | None) -> str:
    return _with_unit(value, 0, "ms")


@dataclass(frozen=True, slots=True)
class FrameStats:
    """Frame values besides the FPS; ``None`` = not available."""

    one_percent_low: float | None = None
    point_one_percent_low: float | None = None
    stutters_per_minute: int | None = None
    bound: BoundState | None = None
    pc_latency_ms: float | None = None


def frame_rows(stats: FrameStats | None, live: bool) -> tuple[OverlayRow, ...]:
    """Rows under the graph. ``live`` is False when no frames arrive (FPS "—").

    Lows and stutters are always shown ("—" if missing or not live). "Limit" and
    "PC-Latenz" are hidden when their value is missing or no frames arrive.
    """
    s = stats if stats is not None and live else FrameStats()
    rows = [
        OverlayRow("1%-Low", fmt_fps(s.one_percent_low), "low_1"),
        OverlayRow("0,1%-Low", fmt_fps(s.point_one_percent_low), "low_01"),
        OverlayRow("Stotterer", fmt_per_minute(s.stutters_per_minute), "stutter"),
    ]
    if s.bound is not None:
        rows.append(OverlayRow("Limit", fmt_bound(s.bound), "bound"))
    latency = fmt_ms(s.pc_latency_ms)
    if latency != MISSING:
        rows.append(OverlayRow("PC-Latenz", latency, "pc_latency"))
    return tuple(rows)


@dataclass(frozen=True, slots=True)
class OverlayText:
    """Everything the tile shows, already as text."""

    process: str  # target process name, "Peeky" while there is none
    fps: str  # number only; the window draws ``fps_unit`` next to it
    gpu_name: str
    rows: tuple[OverlayRow, ...]  # sensor rows under the GPU name
    frame_rows: tuple[OverlayRow, ...] = ()  # lows, stutters, limit, latency (M3.5)
    gpu_temp: OverlayRow = OverlayRow("GPU-Temp", MISSING, "gpu_temp")  # "Kompakt" (M4.4)
    status: str | None = None  # one line under the process name; None keeps the old height
    fps_unit: str = "FPS"  # drawn next to the big number; "" draws none


def is_stale(snapshot: SensorSnapshot, now: float, stale_after_s: float = STALE_AFTER_S) -> bool:
    """True if the snapshot is older than ``stale_after_s`` (same clock as ``timestamp``)."""
    return snapshot.timestamp is not None and now - snapshot.timestamp > stale_after_s


def overlay_text(
    snapshot: SensorSnapshot,
    now: float | None = None,
    process: str | None = None,
    fps: float | None = None,
    frames: FrameStats | None = None,
) -> OverlayText:
    """Turn sensor values, target process, FPS and frame values into the tile's text.

    With ``now`` given, a stale snapshot is shown as all "—" rather than as old values.
    ``fps`` is already ``None`` when no frames arrived (see ``metrics.live_fps``); then
    the frame rows show "—" or are hidden as well (see ``frame_rows``).
    """
    s = SensorSnapshot() if now is not None and is_stale(snapshot, now) else snapshot
    return OverlayText(
        process=process or "Peeky",
        fps=fmt_fps(fps),
        gpu_name=s.gpu_name or MISSING,
        frame_rows=frame_rows(frames, live=fps is not None),
        gpu_temp=OverlayRow("GPU-Temp", fmt_temp(s.gpu_temp_c), "gpu_temp"),
        rows=(
            OverlayRow(
                "CPU", _join(fmt_percent(s.cpu_load_percent), fmt_temp(s.cpu_temp_c)), "cpu"
            ),
            OverlayRow(
                "GPU",
                _join(
                    fmt_percent(s.gpu_load_percent),
                    fmt_temp(s.gpu_temp_c),
                    fmt_mhz(s.gpu_clock_mhz),
                ),
                "gpu",
            ),
            OverlayRow("VRAM", fmt_used_total_gb(s.vram_used_gb, s.vram_total_gb), "vram"),
            OverlayRow("RAM", fmt_used_total_gb(s.ram_used_gb, s.ram_total_gb), "ram"),
        ),
    )


def recording_status(remaining_s: float) -> str:
    """ "Benchmark · noch {n} s" where n = max(1, ceil(remaining_s)). 60.0 -> 60, 0.1 -> 1."""
    seconds = max(1, math.ceil(remaining_s))
    return f"Benchmark · noch {seconds} s"


def countdown_text(digit: int) -> OverlayText:
    """Countdown tile: process "Benchmark", the digit as FPS, no unit, one "Start" row."""
    return OverlayText(
        process="Benchmark",
        fps=str(digit),
        gpu_name=MISSING,
        rows=(),
        frame_rows=(OverlayRow("Start", f"in {digit} s", "benchmark"),),
        fps_unit="",
    )


def summary_text(summary: Summary) -> OverlayText:
    """Session summary as overlay text. The same ``Summary`` the evaluation dialog uses."""
    duration = MISSING if summary.duration_s is None else format_session_time(summary.duration_s)
    rows = [
        OverlayRow("1%-Low", fmt_fps(summary.one_percent_low), "low_1"),
        OverlayRow("0,1%-Low", fmt_fps(summary.point_one_percent_low), "low_01"),
        OverlayRow("Dauer", duration, "duration"),
        OverlayRow("Stotterer", _fmt_stutter_rate(summary.stutters_per_minute), "stutter"),
    ]
    bounds = summary.bounds
    if bounds is not None:
        gpu = fmt_percent(bounds.gpu * 100)
        cpu = fmt_percent(bounds.cpu * 100)
        rows.append(OverlayRow("Limit", f"GPU {gpu}  CPU {cpu}", "bounds"))
    rows.append(OverlayRow("GPU max", fmt_temp(summary.max_gpu_temp_c), "gpu_max"))
    rows.append(OverlayRow("CPU max", fmt_temp(summary.max_cpu_temp_c), "cpu_max"))
    return OverlayText(
        process="Benchmark",
        fps=fmt_fps(summary.avg_fps),
        gpu_name=MISSING,
        rows=(),
        frame_rows=tuple(rows),
        fps_unit="FPS",
    )


def _fmt_stutter_rate(value: float | None) -> str:
    """Stutters per minute: "—" if missing, "{n}/min" near an integer, else one decimal."""
    if value is None or not math.isfinite(value):
        return MISSING
    nearest = round(value)
    if abs(value - nearest) <= 0.05:
        return f"{int(nearest)}/min"
    return f"{value:.1f}/min".replace(".", ",")
