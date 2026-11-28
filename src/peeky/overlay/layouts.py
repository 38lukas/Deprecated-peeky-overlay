"""Overlay layouts and tile measures (M4.4). Pure: no Qt.

``layout_plan`` decides what a layout shows, ``tile_content`` picks the matching text,
``tile_metrics`` scales the tile's measures. The window only draws the result.

Layouts:

* **Nur FPS**: process name and FPS number.
* **Kompakt**: process name, FPS, 1%-Low and GPU temperature.
* **Standard**: everything (process, FPS, graph, lows, stutters, limit, PC latency, GPU
  name, sensor rows), filtered by the ``MetricToggles`` checkboxes.
* **Benchmark**: process name and three big numbers: FPS, 1%-Low, 0,1%-Low. No graph and
  no sensor rows, so the numbers stay readable on recordings and from a distance.

The checkboxes only filter "Standard"; the other layouts are fixed presets. The process
name has no checkbox: it tells which game is being measured.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from peeky.overlay.text import OverlayRow, OverlayText
from peeky.settings import Layout, MetricToggles

FRAME_ROW_KEYS = ("low_1", "low_01", "stutter", "bound", "pc_latency")
SENSOR_ROW_KEYS = ("cpu", "gpu", "vram", "ram")


@dataclass(frozen=True, slots=True)
class LayoutPlan:
    """What a layout shows; row keys are ``OverlayRow.key`` values, in display order."""

    process: bool = True
    fps: bool = True
    big: bool = False  # benchmark: bigger FPS number
    big_rows: tuple[str, ...] = ()  # drawn as big numbers under the FPS
    graph: bool = False
    frame_rows: tuple[str, ...] = ()
    gpu_name: bool = False
    sensor_rows: tuple[str, ...] = ()


def layout_plan(layout: Layout, toggles: MetricToggles) -> LayoutPlan:
    match layout:
        case Layout.FPS_ONLY:
            return LayoutPlan()
        case Layout.COMPACT:
            return LayoutPlan(frame_rows=("low_1", "gpu_temp"))
        case Layout.BENCHMARK:
            return LayoutPlan(big=True, big_rows=("low_1", "low_01"))
        case _:
            return LayoutPlan(
                fps=toggles.fps,
                graph=toggles.graph,
                frame_rows=tuple(k for k in FRAME_ROW_KEYS if getattr(toggles, k)),
                gpu_name=toggles.gpu_name,
                sensor_rows=tuple(k for k in SENSOR_ROW_KEYS if getattr(toggles, k)),
            )


# Temporary plans while a benchmark banner is showing. The saved layout is not changed.
COUNTDOWN_PLAN = LayoutPlan(big=True, frame_rows=("benchmark",))
SUMMARY_PLAN = LayoutPlan(
    big=True,
    big_rows=("low_1", "low_01"),
    frame_rows=("duration", "stutter", "bounds", "gpu_max", "cpu_max"),
)


@dataclass(frozen=True, slots=True)
class TileContent:
    """The text to draw; ``None`` or empty means the part is hidden."""

    process: str | None
    fps: str | None
    big: bool
    big_rows: tuple[OverlayRow, ...]
    graph: bool
    frame_rows: tuple[OverlayRow, ...]
    gpu_name: str | None
    sensor_rows: tuple[OverlayRow, ...]
    status: str | None = None  # line under the process name
    fps_unit: str = "FPS"  # "" draws the big number with no unit


def pick_rows(rows: Iterable[OverlayRow], keys: tuple[str, ...]) -> tuple[OverlayRow, ...]:
    """Rows with the given keys, in the order of ``keys``. Keys without a row (hidden
    "Limit" or "PC-Latenz") are skipped."""
    by_key = {row.key: row for row in rows}
    return tuple(by_key[key] for key in keys if key in by_key)


def tile_content(text: OverlayText, plan: LayoutPlan) -> TileContent:
    pool = (*text.frame_rows, *text.rows, text.gpu_temp)
    return TileContent(
        process=text.process if plan.process else None,
        fps=text.fps if plan.fps else None,
        big=plan.big,
        big_rows=pick_rows(pool, plan.big_rows),
        graph=plan.graph,
        frame_rows=pick_rows(pool, plan.frame_rows),
        gpu_name=text.gpu_name if plan.gpu_name else None,
        sensor_rows=pick_rows(pool, plan.sensor_rows),
        status=text.status,
        fps_unit=text.fps_unit,
    )


@dataclass(frozen=True, slots=True)
class TileMetrics:
    """Tile measures in logical pixels and font sizes in points, already scaled."""

    width: int
    padding_x: int
    padding_y: int
    radius: int
    label_width: int  # sensor rows ("VRAM")
    frame_label_width: int  # "0,1%-Low", "Stotterer", "PC-Latenz", "GPU-Temp"
    graph_height: int
    row_gap: int
    section_gap: int
    unit_gap: int  # between a big number and its unit
    process_pt: float
    fps_pt: float
    big_fps_pt: float
    big_row_pt: float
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
    graph_height=52,
    row_gap=2,
    section_gap=8,
    unit_gap=6,
    process_pt=10,
    fps_pt=26,
    big_fps_pt=36,
    big_row_pt=24,
    unit_pt=11,
    title_pt=11,
    row_pt=11,
)


def scaled(value: float, scale_percent: int) -> int:
    """``value`` × ``scale_percent`` / 100, rounded; never below 1 for a positive value."""
    result = round(value * scale_percent / 100)
    return max(result, 1) if value > 0 else result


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
        graph_height=scaled(_BASE.graph_height, scale_percent),
        row_gap=scaled(_BASE.row_gap, scale_percent),
        section_gap=scaled(_BASE.section_gap, scale_percent),
        unit_gap=scaled(_BASE.unit_gap, scale_percent),
        process_pt=_BASE.process_pt * factor,
        fps_pt=_BASE.fps_pt * factor,
        big_fps_pt=_BASE.big_fps_pt * factor,
        big_row_pt=_BASE.big_row_pt * factor,
        unit_pt=_BASE.unit_pt * factor,
        title_pt=_BASE.title_pt * factor,
        row_pt=_BASE.row_pt * factor,
    )
