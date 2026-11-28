"""Resolved overlay style (M8.2, M8.5). No Qt."""

import inspect

import pytest

from peeky.overlay.style import (
    WidthSample,
    auto_width_samples,
    label_for,
    resolve_style,
    standard_keys,
    value_samples,
)
from peeky.settings import (
    COLOR_FIELDS,
    METRIC_IDS,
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
    parse_color,
)


def test_peeky_measures_at_scale_100() -> None:
    resolved = resolve_style(OverlayStyle())
    assert resolved.padding_x == 16
    assert resolved.padding_y == 12
    assert resolved.radius == 10
    assert resolved.graph_height == 52
    assert resolved.width == 280
    assert resolved.border_px == 0
    assert resolved.row_gap == 2
    assert resolved.section_gap == 8
    assert resolved.outline_px == 1
    assert resolved.shadow_px == 1
    assert resolved.fps_pt == 26
    assert resolved.process_pt == 10
    assert resolved.value_pt == 11
    assert resolved.label_pt == 11
    assert resolved.big_fps_pt == 36
    assert resolved.big_row_pt == 24
    assert resolved.unit_pt == 11
    assert resolved.background == (20, 22, 28, 220)


def test_scale_200_doubles_pixels_and_fps_point_size() -> None:
    resolved = resolve_style(OverlayStyle(), 200)
    assert resolved.width == 560
    assert resolved.padding_x == 32
    assert resolved.padding_y == 24
    assert resolved.radius == 20
    assert resolved.graph_height == 104
    assert resolved.row_gap == 4
    assert resolved.section_gap == 16
    assert resolved.outline_px == 2
    assert resolved.shadow_px == 2
    assert resolved.fps_pt == 52
    assert resolved.background == (20, 22, 28, 220)


def test_scale_75_rounds_width_and_keeps_fractional_points() -> None:
    resolved = resolve_style(OverlayStyle(), 75)
    assert resolved.width == round(280 * 0.75) == 210
    assert resolved.fps_pt == 19.5


@pytest.mark.parametrize("scale", [75, 100, 200])
def test_zero_border_stays_zero(scale: int) -> None:
    assert resolve_style(OverlayStyle(border_px=0), scale).border_px == 0


def test_benchmark_ratios_at_scale_200() -> None:
    resolved = resolve_style(OverlayStyle(), 200)
    assert resolved.big_fps_pt / resolved.fps_pt == 36 / 26
    assert resolved.big_row_pt / resolved.value_pt == 24 / 11
    assert resolved.unit_pt == resolved.label_pt


def test_every_colour_role_is_parsed() -> None:
    style = OverlayStyle()
    resolved = resolve_style(style, 200)
    for name in COLOR_FIELDS:
        assert getattr(resolved, name) == parse_color(getattr(style, name))


def test_choices_pass_through_and_auto_width_is_unmeasured() -> None:
    style = OverlayStyle(
        background_shape=BackgroundShape.PER_ROW,
        font_family="Consolas",
        font_weight=FontWeight.BOLD,
        text_effect=TextEffect.SHADOW,
        label_style=LabelStyle.NONE,
        show_units=False,
        value_align=ValueAlign.RIGHT,
        tabular_figures=False,
        graph_style=GraphStyle.BARS,
        show_graph_reference=False,
        show_stutter_marks=False,
        fps_placement=FpsPlacement.ROW,
        color_target=ColorTarget.VALUE_AND_LABEL,
        width_mode=WidthMode.AUTO,
        width_px=400,
        metric_order=("cpu", "gpu"),
    )
    resolved = resolve_style(style, 200)
    assert resolved.background_shape is style.background_shape
    assert resolved.font_family == "Consolas"
    assert resolved.font_weight is style.font_weight
    assert resolved.text_effect is style.text_effect
    assert resolved.label_style is style.label_style
    assert resolved.show_units is style.show_units
    assert resolved.value_align is style.value_align
    assert resolved.tabular_figures is style.tabular_figures
    assert resolved.graph_style is style.graph_style
    assert resolved.show_graph_reference is style.show_graph_reference
    assert resolved.show_stutter_marks is style.show_stutter_marks
    assert resolved.fps_placement is style.fps_placement
    assert resolved.color_target is style.color_target
    assert resolved.width_mode is WidthMode.AUTO
    assert resolved.metric_order == style.metric_order
    assert resolved.metric_order[:2] == ("cpu", "gpu")
    assert resolved.width == 0


def _texts(samples: tuple[WidthSample, ...], role: str) -> list[str]:
    return [sample.text for sample in samples if sample.role == role]


def test_auto_width_samples_are_fixed_german_texts() -> None:
    assert list(inspect.signature(auto_width_samples).parameters) == ["style"]
    style = OverlayStyle()
    samples = auto_width_samples(style)
    assert samples == auto_width_samples(style)
    assert _texts(samples, "process") == ["88888888.exe"]
    assert _texts(samples, "fps") == ["888"]
    assert "FPS" in _texts(samples, "unit")
    assert "100 %  100 °C  8888 MHz" in _texts(samples, "sensor_value")
    assert "100 %  100 °C" in _texts(samples, "sensor_value")
    assert "88,8 / 88,8 GB" in _texts(samples, "sensor_value")
    assert {"888/min", "ausgeglichen", "888 ms", "100 °C"} <= set(_texts(samples, "frame_value"))
    assert "PC-Latenz" in _texts(samples, "frame_label")
    assert "0,1%-Low" in _texts(samples, "frame_label")
    assert "VRAM" in _texts(samples, "sensor_label")
    assert _texts(samples, "title")
    texts = " ".join(sample.text for sample in samples)
    assert "88,8" in texts
    assert "88.8" not in texts
    assert len(set(samples)) == len(samples)


def test_show_units_false_drops_fps_and_gb() -> None:
    samples = auto_width_samples(OverlayStyle(show_units=False))
    assert "FPS" not in _texts(samples, "unit")
    assert "100  100  8888" in _texts(samples, "sensor_value")
    assert "88,8 / 88,8" in _texts(samples, "sensor_value")
    values = " ".join(_texts(samples, "frame_value") + _texts(samples, "sensor_value"))
    assert "GB" not in values
    assert "MHz" not in values
    assert "°C" not in values
    assert "/min" not in values


def test_label_sample_follows_label_style() -> None:
    short = auto_width_samples(OverlayStyle(label_style=LabelStyle.SHORT))
    assert "Latenz" in _texts(short, "frame_label")
    assert "PC-Latenz" not in _texts(short, "frame_label")
    none = auto_width_samples(OverlayStyle(label_style=LabelStyle.NONE))
    assert not _texts(none, "frame_label")
    assert not _texts(none, "sensor_label")
    assert _texts(none, "unit") == ["FPS"]
    assert "888 FPS" in _texts(none, "frame_value")


def test_value_samples_cover_every_metric_and_ignore_live_values() -> None:
    assert list(inspect.signature(value_samples).parameters) == ["show_units"]
    with_units = value_samples(True)
    assert set(METRIC_IDS) - {"graph"} <= set(with_units)
    assert with_units["fps"] == "888"
    assert with_units["vram"] == "88,8 / 88,8 GB"
    assert with_units["gpu"] == "100 %  100 °C  8888 MHz"
    assert value_samples(False)["vram"] == "88,8 / 88,8"


def test_label_for_matches_the_text_module() -> None:
    assert label_for("pc_latency", LabelStyle.LONG) == "PC-Latenz"
    assert label_for("pc_latency", LabelStyle.SHORT) == "Latenz"
    assert label_for("low_01", LabelStyle.NONE) == ""
    assert label_for("gpu_max", LabelStyle.SHORT) == "GPU max"


def test_standard_keys_orders_named_then_canonical() -> None:
    enabled = dict.fromkeys(METRIC_IDS, True)
    keys = standard_keys(("ram", "nope", "fps", "fps"), enabled)
    rest = tuple(metric_id for metric_id in METRIC_IDS if metric_id not in {"ram", "fps"})
    assert keys == ("ram", "fps", *rest)
    assert "nope" not in keys
    assert len(keys) == len(set(keys)) == len(METRIC_IDS)
    assert "process" not in standard_keys(("process", "fps"), {})


def test_standard_keys_omits_disabled_and_keeps_missing() -> None:
    keys = standard_keys(("ram", "fps", "graph"), {"fps": False})
    assert "fps" not in keys
    assert keys[0] == "ram"
    assert "graph" in keys
    assert "low_1" in keys
    assert keys.count("ram") == 1


def test_style_module_does_not_import_qt_or_layouts() -> None:
    import peeky.overlay.style as style_module

    source = inspect.getsource(style_module)
    assert "peeky.overlay.layouts" not in source
    assert "peeky.overlay.tile" not in source
    assert "PySide6" not in source
    assert "devicePixelRatio" in source
