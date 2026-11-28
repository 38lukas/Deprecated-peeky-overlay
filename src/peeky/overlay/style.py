"""Resolved overlay style (M8.2, M8.5). No Qt.

``resolve_style`` turns an ``OverlayStyle`` and a scale percent into colours as
``(r, g, b, a)`` and into measures. Pixel fields are logical pixels only. Do not
multiply by devicePixelRatio: Qt's logical coordinates already follow the monitor
DPI, and multiplying again would double-scale. Font sizes stay in points.

``auto_width_samples`` returns fixed German sample strings for automatic width.
It never sees a live value. ``standard_keys`` is the Standard-layout row order.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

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

# Longest caption per label style. "Keine" draws no label, so it has no sample.
_LABEL_SAMPLES: dict[LabelStyle, str] = {
    LabelStyle.LONG: "PC-Latenz",
    LabelStyle.SHORT: "Latenz",
}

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


@dataclass(frozen=True, slots=True)
class WidthSample:
    """One fixed string used to measure automatic tile width. Never a live value."""

    text: str
    role: str  # "process", "fps", "value" or "label"


def auto_width_samples(style: OverlayStyle) -> tuple[WidthSample, ...]:
    """Fixed German samples for the widest text of each role. Only ``style`` is read.

    There is no live-value argument: the current FPS cannot change the result.
    Decimal comma, not a point. ``show_units`` chooses ``"888 FPS"`` or ``"888"``,
    ``"88,8 / 88,8 GB"`` or ``"88,8 / 88,8"``, and ``"888/min"`` or ``"888"``.
    ``"ausgeglichen"`` is always included. The label sample is ``"PC-Latenz"``
    when labels are long, ``"Latenz"`` when they are short, and absent when the
    label style is none.
    """
    units = style.show_units
    samples = [
        WidthSample("88888888.exe", "process"),
        WidthSample("888 FPS" if units else "888", "fps"),
        WidthSample("88,8 / 88,8 GB" if units else "88,8 / 88,8", "value"),
        WidthSample("ausgeglichen", "value"),
        WidthSample("888/min" if units else "888", "value"),
    ]
    label = _LABEL_SAMPLES.get(style.label_style)
    if label is not None:
        samples.append(WidthSample(label, "label"))
    return tuple(samples)


def standard_keys(order: Sequence[str], enabled: Mapping[str, bool]) -> tuple[str, ...]:
    """Row ids for the Standard layout, in display order.

    ``normalize_metric_order`` drops unknown ids, keeps the first occurrence and
    appends missing ids in canonical order. The process name is not a metric id
    and is not part of this list. A key is kept when ``enabled.get(key, True)``
    is true: an explicit ``False`` omits it, a missing key stays.
    """
    return tuple(key for key in normalize_metric_order(order) if enabled.get(key, True))
