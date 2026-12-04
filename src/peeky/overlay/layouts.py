"""Overlay layouts and tile measures (M4.4). Pure: no Qt.

``layout_plan`` decides what a layout shows, ``tile_content`` picks the matching text,
``tile_metrics`` scales the tile's measures. The window only draws the result.

Layouts, both fixed; the process name and the FPS number come first in each:

* **Kompakt**: 1%-Low and GPU temperature.
* **Standard**: graph, lows, stutters, limit, PC latency, GPU name and sensor rows.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from peeky.overlay.text import OverlayRow, OverlayText
from peeky.overlay.thresholds import Level
from peeky.settings import Layout

FRAME_ROW_KEYS = ("low_1", "low_01", "stutter", "bound", "pc_latency")
SENSOR_ROW_KEYS = ("cpu", "gpu", "vram", "ram")


@dataclass(frozen=True, slots=True)
class LayoutPlan:
    """What a layout shows; row keys are ``OverlayRow.key`` values, in display order."""

    graph: bool = False
    frame_rows: tuple[str, ...] = ()
    gpu_name: bool = False
    sensor_rows: tuple[str, ...] = ()


def layout_plan(layout: Layout) -> LayoutPlan:
    if layout is Layout.COMPACT:
        return LayoutPlan(frame_rows=("low_1", "gpu_temp"))
    return LayoutPlan(
        graph=True, frame_rows=FRAME_ROW_KEYS, gpu_name=True, sensor_rows=SENSOR_ROW_KEYS
    )


@dataclass(frozen=True, slots=True)
class TileContent:
    """The text to draw; ``None`` or empty means the part is hidden."""

    process: str
    fps: str
    graph: bool
    frame_rows: tuple[OverlayRow, ...]
    gpu_name: str | None
    sensor_rows: tuple[OverlayRow, ...]
    fps_level: Level | None = None


def pick_rows(rows: Iterable[OverlayRow], keys: tuple[str, ...]) -> tuple[OverlayRow, ...]:
    """Rows with the given keys, in the order of ``keys``. Keys without a row (hidden
    "Limit" or "PC-Latenz") are skipped."""
    by_key = {row.key: row for row in rows}
    return tuple(by_key[key] for key in keys if key in by_key)


def tile_content(text: OverlayText, plan: LayoutPlan) -> TileContent:
    pool = (*text.frame_rows, *text.rows, text.gpu_temp)
    return TileContent(
        process=text.process,
        fps=text.fps,
        graph=plan.graph,
        frame_rows=pick_rows(pool, plan.frame_rows),
        gpu_name=text.gpu_name if plan.gpu_name else None,
        sensor_rows=pick_rows(pool, plan.sensor_rows),
        fps_level=text.fps_level,
    )


@dataclass(frozen=True, slots=True)
class TileMetrics:
    """Tile measures in logical pixels and font sizes in points, already scaled."""

    width: int
    padding_x: int
    padding_y: int
    radius: int
    # Smallest label columns. The tile widens them to
    # the measured labels plus ``label_gap``.
    label_width: int  # sensor rows ("VRAM")
    frame_label_width: int  # "0,1%-Low", "Stotterer", "PC-Latenz", "GPU-Temp"
    label_gap: int  # least space between a measured label and its value
    graph_height: int
    row_gap: int
    section_gap: int
    unit_gap: int  # between a big number and its unit
    process_pt: float
    fps_pt: float
    unit_pt: float
    title_pt: float
    row_pt: float


# Measures at 100 %.
_BASE = TileMetrics(
    width=280,
    padding_x=16,
    padding_y=12,
    radius=10,
    label_width=52,
    frame_label_width=76,
    label_gap=4,
    graph_height=52,
    row_gap=2,
    section_gap=8,
    unit_gap=6,
    process_pt=10,
    fps_pt=26,
    unit_pt=11,
    title_pt=11,
    row_pt=11,
)


def scaled(value: float, scale_percent: int) -> int:
    """``value`` × ``scale_percent`` / 100, rounded; never below 1 for a positive value."""
    result = round(value * scale_percent / 100)
    return max(result, 1) if value > 0 else result


SCALE_MIN = 75
SCALE_MAX = 200
SCALE_STEP = 5


def stepped_scale(scale_percent: int, steps: int) -> int:
    """Scale after ``steps`` wheel notches (negative shrinks), in 5-% steps, kept in 75–200.

    An off-grid value snaps to the 5-% grid in the direction of the turn.
    """
    if steps == 0:
        return scale_percent
    if steps > 0:
        base = scale_percent // SCALE_STEP * SCALE_STEP
    else:
        base = -(-scale_percent // SCALE_STEP) * SCALE_STEP
    return max(SCALE_MIN, min(SCALE_MAX, base + steps * SCALE_STEP))


def tile_metrics(scale_percent: int = 100) -> TileMetrics:
    """All measures scaled by ``scale_percent`` (settings range 75–200)."""
    factor = scale_percent / 100
    return TileMetrics(
        width=scaled(_BASE.width, scale_percent),
        padding_x=scaled(_BASE.padding_x, scale_percent),
        padding_y=scaled(_BASE.padding_y, scale_percent),
        radius=scaled(_BASE.radius, scale_percent),
        label_width=scaled(_BASE.label_width, scale_percent),
        frame_label_width=scaled(_BASE.frame_label_width, scale_percent),
        label_gap=scaled(_BASE.label_gap, scale_percent),
        graph_height=scaled(_BASE.graph_height, scale_percent),
        row_gap=scaled(_BASE.row_gap, scale_percent),
        section_gap=scaled(_BASE.section_gap, scale_percent),
        unit_gap=scaled(_BASE.unit_gap, scale_percent),
        process_pt=_BASE.process_pt * factor,
        fps_pt=_BASE.fps_pt * factor,
        unit_pt=_BASE.unit_pt * factor,
        title_pt=_BASE.title_pt * factor,
        row_pt=_BASE.row_pt * factor,
    )
