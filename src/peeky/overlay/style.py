"""Resolved overlay style (M8.2, M8.5). No Qt.

``resolve_style`` turns an ``OverlayStyle`` and a scale percent into colours as
``(r, g, b, a)`` and into measures. Pixel fields are logical pixels only. Do not
multiply by devicePixelRatio: Qt's logical coordinates already follow the monitor
DPI, and multiplying again would double-scale. Font sizes stay in points.

``auto_width_samples`` returns fixed German sample strings for automatic width,
``value_samples`` the widest value per metric id (for "Leiste"). Neither sees a
live value. ``standard_keys`` is the Standard-layout row order.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from peeky.overlay.text import caption
from peeky.settings import (
    COLOR_FIELDS,
    BackgroundShape,
    ColorTarget,
    FontWeight,
    FpsPlacement,
    GraphStyle,
    LabelStyle,
    OverlayStyle,
    TextEffect,
    ValueAlign,
    WidthMode,
    normalize_metric_order,
    parse_color,
)

# TileMetrics at 100 %: big FPS is 36 pt beside 26 pt, big rows are 24 pt beside 11 pt.
_BIG_FPS_PT_AT_100 = 36
_FPS_PT_AT_100 = 26
_BIG_ROW_PT_AT_100 = 24
_VALUE_PT_AT_100 = 11


def scaled(value: float, scale_percent: int) -> int:
    """``value`` × ``scale_percent`` / 100, rounded; never below 1 for a positive value.

    Logical pixels only. Do not multiply by devicePixelRatio. Qt's logical
    coordinates already follow the monitor DPI; multiplying again would
    double-scale. A zero length (a border of 0) stays 0 at every scale.
    """
    result = round(value * scale_percent / 100)
    return max(result, 1) if value > 0 else result


@dataclass(frozen=True, slots=True)
class ResolvedStyle:
    """Style ready to measure and paint. Frozen. Colours and numbers only, no Qt.

    Colours are ``(r, g, b, a)`` from ``parse_color``. Pixel fields are already
    scaled logical pixels. ``width`` is 0 when ``width_mode`` is automatic: font
    metrics are unknown here, and the tile measures ``auto_width_samples`` later.
    Point sizes are scaled and not rounded to integers. ``big_fps_pt``,
    ``big_row_pt`` and ``unit_pt`` keep the Benchmark ratios from ``TileMetrics``
    at 100 % (36/26, 24/11, and the label size).
    """

    background: tuple[int, int, int, int]
    border: tuple[int, int, int, int]
    text: tuple[int, int, int, int]
    label: tuple[int, int, int, int]
    accent: tuple[int, int, int, int]
    good: tuple[int, int, int, int]
    warn: tuple[int, int, int, int]
    bad: tuple[int, int, int, int]
    graph_reference: tuple[int, int, int, int]
    graph_fill: tuple[int, int, int, int]
    effect: tuple[int, int, int, int]

    radius: int
    border_px: int
    padding_x: int
    padding_y: int
    row_gap: int
    section_gap: int
    outline_px: int
    shadow_px: int
    width: int  # 0 when automatic; the tile measures auto_width_samples later
    graph_height: int

    process_pt: float
    fps_pt: float
    value_pt: float
    label_pt: float
    big_fps_pt: float
    big_row_pt: float
    unit_pt: float

    background_shape: BackgroundShape
    font_family: str
    font_weight: FontWeight
    text_effect: TextEffect
    label_style: LabelStyle
    show_units: bool
    value_align: ValueAlign
    tabular_figures: bool
    graph_style: GraphStyle
    show_graph_reference: bool
    show_stutter_marks: bool
    fps_placement: FpsPlacement
    color_target: ColorTarget
    width_mode: WidthMode
    metric_order: tuple[str, ...]


def resolve_style(style: OverlayStyle, scale_percent: int = 100) -> ResolvedStyle:
    """Scale ``style`` into colours and measures.

    Pixel fields are logical pixels (see ``scaled``). Point sizes are multiplied
    by ``scale_percent / 100`` once and left fractional. With
    ``WidthMode.FIXED``, ``width`` is ``width_px`` scaled. With
    ``WidthMode.AUTO``, ``width`` is 0: this function does not know font metrics,
    and the tile measures the pixel width from ``auto_width_samples`` later.
    ``metric_order`` is already normalized and is passed through unchanged.
    """
    factor = scale_percent / 100
    fps_pt = style.fps_pt * factor
    value_pt = style.value_pt * factor
    label_pt = style.label_pt * factor
    if style.width_mode == WidthMode.FIXED:
        width = scaled(style.width_px, scale_percent)
    else:
        width = 0
    return ResolvedStyle(
        **{name: parse_color(getattr(style, name)) for name in COLOR_FIELDS},
        radius=scaled(style.corner_radius_px, scale_percent),
        border_px=scaled(style.border_px, scale_percent),
        padding_x=scaled(style.padding_x_px, scale_percent),
        padding_y=scaled(style.padding_y_px, scale_percent),
        row_gap=scaled(style.row_gap_px, scale_percent),
        section_gap=scaled(style.section_gap_px, scale_percent),
        outline_px=scaled(style.outline_px, scale_percent),
        shadow_px=scaled(style.shadow_px, scale_percent),
        width=width,
        graph_height=scaled(style.graph_height_px, scale_percent),
        process_pt=style.process_pt * factor,
        fps_pt=fps_pt,
        value_pt=value_pt,
        label_pt=label_pt,
        big_fps_pt=fps_pt * _BIG_FPS_PT_AT_100 / _FPS_PT_AT_100,
        big_row_pt=value_pt * _BIG_ROW_PT_AT_100 / _VALUE_PT_AT_100,
        unit_pt=label_pt,
        background_shape=style.background_shape,
        font_family=style.font_family,
        font_weight=style.font_weight,
        text_effect=style.text_effect,
        label_style=style.label_style,
        show_units=style.show_units,
        value_align=style.value_align,
        tabular_figures=style.tabular_figures,
        graph_style=style.graph_style,
        show_graph_reference=style.show_graph_reference,
        show_stutter_marks=style.show_stutter_marks,
        fps_placement=style.fps_placement,
        color_target=style.color_target,
        width_mode=style.width_mode,
        metric_order=style.metric_order,
    )


# Long captions by metric id, as ``overlay.text`` writes them. The GPU name has none.
LONG_LABELS: dict[str, str] = {
    "fps": "FPS",
    "low_1": "1%-Low",
    "low_01": "0,1%-Low",
    "stutter": "Stotterer",
    "bound": "Limit",
    "pc_latency": "PC-Latenz",
    "gpu_name": "",
    "cpu": "CPU",
    "gpu": "GPU",
    "vram": "VRAM",
    "ram": "RAM",
    "gpu_temp": "GPU-Temp",
}

# Rows in the frame column: frame values, "Kompakt" GPU-Temp, FPS as a row, and the
# benchmark countdown and summary rows (their captions have no short form).
_FRAME_KEYS = ("fps", "low_1", "low_01", "stutter", "bound", "pc_latency", "gpu_temp")
_EXTRA_FRAME_LABELS = {
    "benchmark": "Start",
    "duration": "Dauer",
    "bounds": "Limit",
    "gpu_max": "GPU max",
    "cpu_max": "CPU max",
}
_SENSOR_KEYS = ("cpu", "gpu", "vram", "ram")
_BIG_ROW_KEYS = ("low_1", "low_01")

PROCESS_SAMPLE = "88888888.exe"
GPU_NAME_SAMPLE = "NVIDIA GeForce RTX 4090"


def _unit(number: str, unit: str, show_units: bool) -> str:
    return f"{number} {unit}" if show_units else number


def value_samples(show_units: bool) -> dict[str, str]:
    """Widest possible value text per metric id. Fixed strings, never a live value.

    German notation with a decimal comma. Lows and FPS are ``"888"``, loads
    ``"100 %"``, temperatures ``"100 °C"``, the GPU clock ``"8888 MHz"`` and memory
    ``"88,8 / 88,8 GB"``. Without units only the numbers stay.
    """
    percent = _unit("100", "%", show_units)
    temp = _unit("100", "°C", show_units)
    memory = _unit("88,8 / 88,8", "GB", show_units)
    return {
        "fps": "888",
        "low_1": "888",
        "low_01": "888",
        "stutter": "888/min" if show_units else "888",
        "bound": "ausgeglichen",
        "pc_latency": _unit("888", "ms", show_units),
        "gpu_name": GPU_NAME_SAMPLE,
        "cpu": f"{percent}  {temp}",
        "gpu": f"{percent}  {temp}  {_unit('8888', 'MHz', show_units)}",
        "vram": memory,
        "ram": memory,
        "gpu_temp": temp,
    }


def label_for(key: str, label_style: LabelStyle) -> str:
    """Caption of ``key`` for ``label_style``, the same text ``overlay.text`` writes."""
    long = LONG_LABELS.get(key) or _EXTRA_FRAME_LABELS.get(key, "")
    return caption(key, long, label_style)


@dataclass(frozen=True, slots=True)
class WidthSample:
    """One fixed string used to measure automatic tile width. Never a live value.

    Roles: ``process``, ``title`` (GPU name), ``fps`` (a big number), ``unit`` (text
    beside a big number), ``frame_label`` / ``frame_value`` (rows in the frame
    column) and ``sensor_label`` / ``sensor_value`` (sensor rows).
    """

    text: str
    role: str


def auto_width_samples(style: OverlayStyle) -> tuple[WidthSample, ...]:
    """Fixed German samples for the widest text of each role. Only ``style`` is read.

    There is no live-value argument: the current FPS cannot change the result.
    ``show_units`` and ``label_style`` decide which texts are drawn at all. Labels
    follow ``label_for``; with ``LabelStyle.NONE`` there is no label sample, and the
    FPS as a row carries its unit in the value (``"888 FPS"``).
    """
    units = style.show_units
    labels = style.label_style
    values = value_samples(units)
    samples: list[WidthSample] = [
        WidthSample(PROCESS_SAMPLE, "process"),
        WidthSample(GPU_NAME_SAMPLE, "title"),
        WidthSample(values["fps"], "fps"),
    ]
    if units:
        samples.append(WidthSample("FPS", "unit"))
    samples.extend(WidthSample(label_for(key, labels), "unit") for key in _BIG_ROW_KEYS)
    frame_labels = (*_FRAME_KEYS, *_EXTRA_FRAME_LABELS)
    samples.extend(WidthSample(label_for(key, labels), "frame_label") for key in frame_labels)
    samples.extend(WidthSample(values[key], "frame_value") for key in _FRAME_KEYS)
    if units and labels == LabelStyle.NONE:
        samples.append(WidthSample(f"{values['fps']} FPS", "frame_value"))
    samples.extend(
        WidthSample(text, "frame_value")
        for text in (
            "8:88:88",
            f"GPU {_unit('100', '%', units)}  CPU {_unit('100', '%', units)}",
            "in 8 s",
        )
    )
    samples.extend(WidthSample(label_for(key, labels), "sensor_label") for key in _SENSOR_KEYS)
    samples.extend(WidthSample(values[key], "sensor_value") for key in _SENSOR_KEYS)
    unique = dict.fromkeys(sample for sample in samples if sample.text)
    return tuple(unique)


def standard_keys(order: Sequence[str], enabled: Mapping[str, bool]) -> tuple[str, ...]:
    """Row ids for the Standard layout, in display order.

    ``normalize_metric_order`` drops unknown ids, keeps the first occurrence and
    appends missing ids in canonical order. The process name is not a metric id
    and is not part of this list. A key is kept when ``enabled.get(key, True)``
    is true: an explicit ``False`` omits it, a missing key stays.
    """
    return tuple(key for key in normalize_metric_order(order) if enabled.get(key, True))
