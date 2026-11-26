"""Text formatting for the overlay (pure, no Qt).

Missing values are shown as "—", never as 0. Numbers use German notation (decimal
comma, space before the unit).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from peeky.metrics import SensorSnapshot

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


def fmt_fps(value: float | None) -> str:
    """FPS without unit: whole numbers, one decimal below 10 ("0,5"), "—" if missing."""
    if value is not None and math.isfinite(value) and value < 9.95:
        return _number(value, 1)
    return _number(value, 0)


@dataclass(frozen=True, slots=True)
class OverlayText:
    """Everything the tile shows, already as text."""

    process: str  # target process name, "Peeky" while there is none
    fps: str  # number only; the window draws the unit "FPS" next to it
    gpu_name: str
    rows: tuple[OverlayRow, ...]


def is_stale(snapshot: SensorSnapshot, now: float, stale_after_s: float = STALE_AFTER_S) -> bool:
    """True if the snapshot is older than ``stale_after_s`` (same clock as ``timestamp``)."""
    return snapshot.timestamp is not None and now - snapshot.timestamp > stale_after_s


def overlay_text(
    snapshot: SensorSnapshot,
    now: float | None = None,
    process: str | None = None,
    fps: float | None = None,
) -> OverlayText:
    """Turn sensor values, target process and FPS into the tile's text.

    With ``now`` given, a stale snapshot is shown as all "—" rather than as old values.
    ``fps`` is already ``None`` when no frames arrived (see ``metrics.live_fps``).
    """
    s = SensorSnapshot() if now is not None and is_stale(snapshot, now) else snapshot
    return OverlayText(
        process=process or "Peeky",
        fps=fmt_fps(fps),
        gpu_name=s.gpu_name or MISSING,
        rows=(
            OverlayRow("CPU", _join(fmt_percent(s.cpu_load_percent), fmt_temp(s.cpu_temp_c))),
            OverlayRow(
                "GPU",
                _join(
                    fmt_percent(s.gpu_load_percent),
                    fmt_temp(s.gpu_temp_c),
                    fmt_mhz(s.gpu_clock_mhz),
                ),
            ),
            OverlayRow("VRAM", fmt_used_total_gb(s.vram_used_gb, s.vram_total_gb)),
            OverlayRow("RAM", fmt_used_total_gb(s.ram_used_gb, s.ram_total_gb)),
        ),
    )
