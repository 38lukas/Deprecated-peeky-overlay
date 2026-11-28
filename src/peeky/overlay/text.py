"""Text formatting for the overlay (pure, no Qt).

Missing values are shown as "—", never as 0. Numbers use German notation (decimal
comma, space before the unit). The benchmark countdown, the recording status line and
the session summary are built here; the summary numbers come from ``metrics.summarize``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from peeky.metrics import BoundState, SensorSnapshot, Summary, format_session_time
from peeky.overlay.thresholds import Level
from peeky.settings import LabelStyle

MISSING = "—"

# Short captions. Unknown keys keep the long label. "fps" is the big-number unit.
_SHORT_LABELS: dict[str, str] = {
    "fps": "FPS",
    "low_1": "1%",
    "low_01": "0,1%",
    "stutter": "Stotter",
    "bound": "Limit",
    "pc_latency": "Latenz",
    "gpu_name": "GPU",
    "cpu": "CPU",
    "gpu": "GPU",
    "vram": "VRAM",
    "ram": "RAM",
    "gpu_temp": "GPU",
}


def caption(key: str, long: str, label_style: LabelStyle = LabelStyle.LONG) -> str:
    """Row caption. ``none`` is empty, ``short`` uses the map, ``long`` is ``long``."""
    if label_style == LabelStyle.NONE:
        return ""
    if label_style == LabelStyle.SHORT:
        return _SHORT_LABELS.get(key, long)
    return long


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


def _with_unit(value: float | None, decimals: int, unit: str, show_units: bool = True) -> str:
    number = _number(value, decimals)
    if number == MISSING or not show_units:
        return number
    return f"{number} {unit}"


def fmt_percent(value: float | None) -> str:
    return _with_unit(value, 0, "%")


def fmt_temp(value: float | None) -> str:
    return _with_unit(value, 0, "°C")


def fmt_mhz(value: float | None) -> str:
    return _with_unit(value, 0, "MHz")


def fmt_gb(value: float | None) -> str:
    return _with_unit(value, 1, "GB")


def _used_total_gb(used: float | None, total: float | None, show_units: bool) -> str:
    """ "2,2 / 4,0 GB"; without units "2,2 / 4,0". Both missing is "—"."""
    left, right = _number(used, 1), _number(total, 1)
    if left == MISSING and right == MISSING:
        return MISSING
    body = f"{left} / {right}"
    return f"{body} GB" if show_units else body


def fmt_used_total_gb(used: float | None, total: float | None) -> str:
    """ "2,2 / 4,0 GB"; a missing side shows "—", both missing gives just "—"."""
    return _used_total_gb(used, total, True)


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
    # good/warn/bad from ``apply_levels``. None is drawn in the label/text colour.
    level: Level | None = None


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


def _per_minute(count: int | None, show_units: bool) -> str:
    """Stutters as "3/min", or "3" when units are off. "—" if missing."""
    if count is None:
        return MISSING
    return f"{count}/min" if show_units else str(count)


def fmt_per_minute(count: int | None) -> str:
    """Stutters as "3/min"; "—" if missing."""
    return _per_minute(count, True)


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


def _row(key: str, long: str, value: str, label_style: LabelStyle) -> OverlayRow:
    return OverlayRow(caption(key, long, label_style), value, key)


def frame_rows(
    stats: FrameStats | None,
    live: bool,
    *,
    label_style: LabelStyle = LabelStyle.LONG,
    show_units: bool = True,
) -> tuple[OverlayRow, ...]:
    """Rows under the graph. ``live`` is False when no frames arrive (FPS "—").

    Lows and stutters are always shown ("—" if missing or not live). "Limit" and
    "PC-Latenz" are hidden when their value is missing or no frames arrive.
    Defaults keep the long German labels and the units.
    """
    s = stats if stats is not None and live else FrameStats()
    rows = [
        _row("low_1", "1%-Low", fmt_fps(s.one_percent_low), label_style),
        _row("low_01", "0,1%-Low", fmt_fps(s.point_one_percent_low), label_style),
        _row("stutter", "Stotterer", _per_minute(s.stutters_per_minute, show_units), label_style),
    ]
    if s.bound is not None:
        rows.append(_row("bound", "Limit", fmt_bound(s.bound), label_style))
    latency = _with_unit(s.pc_latency_ms, 0, "ms", show_units)
    if latency != MISSING:
        rows.append(_row("pc_latency", "PC-Latenz", latency, label_style))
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
    fps_level: Level | None = None  # set by ``apply_levels``; ``overlay_text`` leaves None


def is_stale(snapshot: SensorSnapshot, now: float, stale_after_s: float = STALE_AFTER_S) -> bool:
    """True if the snapshot is older than ``stale_after_s`` (same clock as ``timestamp``)."""
    return snapshot.timestamp is not None and now - snapshot.timestamp > stale_after_s


def overlay_text(
    snapshot: SensorSnapshot,
    now: float | None = None,
    process: str | None = None,
    fps: float | None = None,
    frames: FrameStats | None = None,
    *,
    label_style: LabelStyle = LabelStyle.LONG,
    show_units: bool = True,
) -> OverlayText:
    """Turn sensor values, target process, FPS and frame values into the tile's text.

    With ``now`` given, a stale snapshot is shown as all "—" rather than as old values.
    ``fps`` is already ``None`` when no frames arrived (see ``metrics.live_fps``); then
    the frame rows show "—" or are hidden as well (see ``frame_rows``). Defaults keep
    long labels and units ("64 °C", "2,2 / 4,0 GB"). Levels stay ``None``.
    """
    s = SensorSnapshot() if now is not None and is_stale(snapshot, now) else snapshot

    def cell(key: str, long: str, value: str) -> OverlayRow:
        return _row(key, long, value, label_style)

    return OverlayText(
        process=process or "Peeky",
        fps=fmt_fps(fps),
        gpu_name=s.gpu_name or MISSING,
        frame_rows=frame_rows(
            frames, fps is not None, label_style=label_style, show_units=show_units
        ),
        gpu_temp=cell("gpu_temp", "GPU-Temp", _with_unit(s.gpu_temp_c, 0, "°C", show_units)),
        rows=(
            cell(
                "cpu",
                "CPU",
                _join(
                    _with_unit(s.cpu_load_percent, 0, "%", show_units),
                    _with_unit(s.cpu_temp_c, 0, "°C", show_units),
                ),
            ),
            cell(
                "gpu",
                "GPU",
                _join(
                    _with_unit(s.gpu_load_percent, 0, "%", show_units),
                    _with_unit(s.gpu_temp_c, 0, "°C", show_units),
                    _with_unit(s.gpu_clock_mhz, 0, "MHz", show_units),
                ),
            ),
            cell("vram", "VRAM", _used_total_gb(s.vram_used_gb, s.vram_total_gb, show_units)),
            cell("ram", "RAM", _used_total_gb(s.ram_used_gb, s.ram_total_gb, show_units)),
        ),
        fps_unit="FPS" if show_units else "",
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


def summary_text(
    summary: Summary,
    *,
    label_style: LabelStyle = LabelStyle.LONG,
    show_units: bool = True,
) -> OverlayText:
    """Session summary as overlay text. The same ``Summary`` the evaluation dialog uses.

    ``label_style`` and ``show_units`` match ``overlay_text``. The countdown is
    unchanged: it has no unit of its own.
    """
    duration = MISSING if summary.duration_s is None else format_session_time(summary.duration_s)
    rows = [
        _row("low_1", "1%-Low", fmt_fps(summary.one_percent_low), label_style),
        _row("low_01", "0,1%-Low", fmt_fps(summary.point_one_percent_low), label_style),
        _row("duration", "Dauer", duration, label_style),
        _row(
            "stutter",
            "Stotterer",
            _fmt_stutter_rate(summary.stutters_per_minute, show_units),
            label_style,
        ),
    ]
    bounds = summary.bounds
    if bounds is not None:
        gpu = _with_unit(bounds.gpu * 100, 0, "%", show_units)
        cpu = _with_unit(bounds.cpu * 100, 0, "%", show_units)
        rows.append(_row("bounds", "Limit", f"GPU {gpu}  CPU {cpu}", label_style))
    rows.append(
        _row(
            "gpu_max",
            "GPU max",
            _with_unit(summary.max_gpu_temp_c, 0, "°C", show_units),
            label_style,
        )
    )
    rows.append(
        _row(
            "cpu_max",
            "CPU max",
            _with_unit(summary.max_cpu_temp_c, 0, "°C", show_units),
            label_style,
        )
    )
    return OverlayText(
        process="Benchmark",
        fps=fmt_fps(summary.avg_fps),
        gpu_name=MISSING,
        rows=(),
        frame_rows=tuple(rows),
        fps_unit="FPS" if show_units else "",
    )


def _fmt_stutter_rate(value: float | None, show_units: bool = True) -> str:
    """Stutters per minute: "—" if missing, "{n}/min" near an integer, else one decimal."""
    if value is None or not math.isfinite(value):
        return MISSING
    nearest = round(value)
    if abs(value - nearest) <= 0.05:
        text = str(int(nearest))
    else:
        text = f"{value:.1f}".replace(".", ",")
    return f"{text}/min" if show_units else text
