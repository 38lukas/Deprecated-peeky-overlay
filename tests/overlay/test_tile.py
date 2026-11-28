import os
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QApplication

from peeky.metrics import BoundState, SensorSnapshot
from peeky.overlay.layouts import TileContent, layout_plan, tile_content, tile_metrics
from peeky.overlay.style import resolve_style
from peeky.overlay.text import FrameStats, OverlayText, overlay_text
from peeky.overlay.tile import TileStyle
from peeky.settings import (
    FpsPlacement,
    LabelStyle,
    Layout,
    MetricToggles,
    OverlayStyle,
    WidthMode,
)
from peeky.settings.themes import builtin_themes

GRAPH = ([16.7] * 50 + [40.0], [False] * 50 + [True], 240)
MARGIN = 24
THEMES = builtin_themes()


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _text(style: OverlayStyle, *, wide: bool = False) -> OverlayText:
    """Every row present. ``wide`` uses the widest possible values (as the samples)."""
    big = 100.0 if wide else 64.0
    snapshot = SensorSnapshot(
        gpu_name="NVIDIA GeForce RTX 4090" if wide else "RTX 4070",
        cpu_load_percent=big,
        cpu_temp_c=big,
        gpu_load_percent=big,
        gpu_temp_c=big,
        gpu_clock_mhz=8888.0 if wide else 2100.0,
        vram_used_gb=88.8 if wide else 2.2,
        vram_total_gb=88.8 if wide else 8.0,
        ram_used_gb=88.8 if wide else 12.5,
        ram_total_gb=88.8 if wide else 32.0,
    )
    frames = FrameStats(
        one_percent_low=888.0 if wide else 120.0,
        point_one_percent_low=888.0 if wide else 90.0,
        stutters_per_minute=888 if wide else 1,
        bound=BoundState.BALANCED,
        pc_latency_ms=888.0 if wide else 21.0,
    )
    return overlay_text(
        snapshot,
        process="game.exe",
        fps=888.0 if wide else 144.0,
        frames=frames,
        label_style=style.label_style,
        show_units=style.show_units,
    )


def _content(style: OverlayStyle, layout: Layout, *, wide: bool = False) -> TileContent:
    plan = layout_plan(layout, MetricToggles(), style.metric_order)
    return tile_content(_text(style, wide=wide), plan)


def _paint_with_margin(tile: TileStyle, content: TileContent) -> tuple[int, int, int, QImage]:
    """Paint at the measured size into a larger transparent image."""
    width, height = tile.width_for(content), tile.height(content)
    image = QImage(width + MARGIN, height + MARGIN, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        bottom = tile.paint(painter, content, (width, height), GRAPH)
    finally:
        painter.end()
    return width, height, bottom, image


def _blank(image: QImage, x: int, y: int, w: int, h: int) -> bool:
    empty = QImage(w, h, QImage.Format.Format_ARGB32)
    empty.fill(Qt.GlobalColor.transparent)
    return image.copy(x, y, w, h) == empty


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("scale", [75, 100, 200])
def test_painted_height_matches_measured_height(
    app: QApplication, layout: Layout, scale: int
) -> None:
    text = overlay_text(
        SensorSnapshot(gpu_name="RTX 4070", cpu_load_percent=12.0),
        process="game.exe",
        fps=144.0,
        frames=FrameStats(one_percent_low=120.0, point_one_percent_low=90.0, stutters_per_minute=0),
    )
    content = tile_content(text, layout_plan(layout, MetricToggles()))
    style = TileStyle(tile_metrics(scale))
    width, height, bottom, image = _paint_with_margin(style, content)
    assert bottom == height
    assert _blank(image, width, 0, MARGIN, height + MARGIN)
    assert _blank(image, 0, height, width + MARGIN, MARGIN)


def test_status_line_increases_the_measured_height(app: QApplication) -> None:
    text = overlay_text(
        SensorSnapshot(gpu_name="RTX 4070", cpu_load_percent=12.0),
        process="game.exe",
        fps=144.0,
    )
    plan = layout_plan(Layout.STANDARD, MetricToggles())
    plain = tile_content(text, plan)
    with_status = tile_content(replace(text, status="Benchmark · noch 60 s"), plan)
    style = TileStyle(tile_metrics(100))
    plain_height = style.height(plain)
    height = style.height(with_status)
    assert height > plain_height
    assert with_status.status == "Benchmark · noch 60 s"
    image = QImage(style.m.width, height, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    try:
        bottom = style.paint(
            painter, with_status, (style.m.width, height), ([16.7] * 20, [False] * 20, 240)
        )
    finally:
        painter.end()
    assert bottom == height


@pytest.mark.parametrize(("theme_name", "style"), THEMES)
@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("scale", [75, 100, 200])
@pytest.mark.parametrize("width_mode", list(WidthMode))
def test_painted_size_matches_measured_size(
    app: QApplication,
    theme_name: str,
    style: OverlayStyle,
    layout: Layout,
    scale: int,
    width_mode: WidthMode,
) -> None:
    """Nothing is painted right of the measured width or below the measured height."""
    style = style.model_copy(update={"width_mode": width_mode})
    tile = TileStyle(tile_metrics(scale), resolve_style(style, scale))
    content = _content(style, layout, wide=True)
    width, height, bottom, image = _paint_with_margin(tile, content)
    assert theme_name
    assert width > 0 and height > 0
    assert bottom == height
    assert _blank(image, width, 0, MARGIN, height + MARGIN)
    assert _blank(image, 0, height, width + MARGIN, MARGIN)


def test_default_resolved_style_matches_the_legacy_tile(app: QApplication) -> None:
    text = overlay_text(
        SensorSnapshot(gpu_name="RTX 4070", cpu_load_percent=12.0, gpu_temp_c=64.0),
        process="game.exe",
        fps=144.0,
        frames=FrameStats(one_percent_low=120.0, point_one_percent_low=90.0, stutters_per_minute=0),
    )
    content = tile_content(text, layout_plan(Layout.STANDARD, MetricToggles()))
    legacy = TileStyle(tile_metrics(100))
    themed = TileStyle(tile_metrics(100), resolve_style(OverlayStyle(), 100))
    assert themed.m.width == legacy.m.width == 280
    assert themed.m.graph_height == 52
    assert (themed.m.padding_x, themed.m.padding_y, themed.m.radius) == (16, 12, 10)
    assert themed.border_px == 0
    assert themed.text_effect.value == "none"
    assert (themed.m.label_width, themed.m.frame_label_width) == (
        legacy.m.label_width,
        legacy.m.frame_label_width,
    )
    bare = replace(content, order=())
    assert themed.height(content) == themed.height(bare)
    assert themed.height(bare) == legacy.height(bare)


def test_default_columns_keep_the_m4_look_when_the_labels_fit(app: QApplication) -> None:
    tile = TileStyle(tile_metrics(100), resolve_style(OverlayStyle(), 100))
    labels = QFontMetrics(tile.row_font)
    gap = tile.m.label_gap
    widest_frame = max(
        labels.horizontalAdvance(text)
        for text in (
            "FPS",
            "1%-Low",
            "0,1%-Low",
            "Stotterer",
            "Limit",
            "PC-Latenz",
            "GPU-Temp",
            "Start",
            "Dauer",
            "GPU max",
            "CPU max",
        )
    )
    if widest_frame + gap <= 76:
        assert tile.m.frame_label_width == 76
    if labels.horizontalAdvance("VRAM") + gap <= 52:
        assert tile.m.label_width == 52
    assert tile.m.frame_label_width >= 76
    assert tile.m.label_width >= 52


@pytest.mark.parametrize(("theme_name", "style"), THEMES)
@pytest.mark.parametrize("label_style", list(LabelStyle))
@pytest.mark.parametrize("scale", [75, 100, 200])
def test_label_columns_fit_the_measured_labels(
    app: QApplication, theme_name: str, style: OverlayStyle, label_style: LabelStyle, scale: int
) -> None:
    style = style.model_copy(update={"label_style": label_style})
    tile = TileStyle(tile_metrics(scale), resolve_style(style, scale))
    text = _text(style)
    labels = QFontMetrics(tile.row_font)
    frame = [row.label for row in (*text.frame_rows, text.gpu_temp)]
    sensor = [row.label for row in text.rows]
    assert theme_name
    if label_style == LabelStyle.NONE:
        assert tile.m.frame_label_width == 0
        assert tile.m.label_width == 0
        assert not any(frame + sensor)
        return
    for label in frame:
        assert labels.horizontalAdvance(label) < tile.m.frame_label_width
    for label in sensor:
        assert labels.horizontalAdvance(label) < tile.m.label_width


@pytest.mark.parametrize(("theme_name", "style"), THEMES)
@pytest.mark.parametrize("scale", [75, 100, 200])
def test_auto_width_fits_the_widest_values_unshortened(
    app: QApplication, theme_name: str, style: OverlayStyle, scale: int
) -> None:
    style = style.model_copy(update={"width_mode": WidthMode.AUTO})
    tile = TileStyle(tile_metrics(scale), resolve_style(style, scale))
    content = _content(style, Layout.STANDARD, wide=True)
    inner = tile.width_for(content) - 2 * tile.m.padding_x
    values = QFontMetrics(tile.value_font)
    assert theme_name
    for row in content.frame_rows:
        assert tile.m.frame_label_width + values.horizontalAdvance(row.value) <= inner
    for row in content.sensor_rows:
        assert tile.m.label_width + values.horizontalAdvance(row.value) <= inner


def test_auto_width_does_not_follow_the_live_fps(app: QApplication) -> None:
    tile = TileStyle(tile_metrics(100), resolve_style(OverlayStyle(width_mode=WidthMode.AUTO), 100))

    def content(fps: str) -> TileContent:
        text = overlay_text(SensorSnapshot(), process="Game.exe", fps=8.0)
        return tile_content(replace(text, fps=fps), layout_plan(Layout.FPS_ONLY, MetricToggles()))

    assert tile.width_for(content("1")) == tile.width_for(content("888"))
    assert tile.width_for(content("8")) == tile.width_for(content("888"))


def test_auto_tile_width_does_not_follow_live_values(app: QApplication) -> None:
    style = OverlayStyle(width_mode=WidthMode.AUTO)
    tile = TileStyle(tile_metrics(100), resolve_style(style, 100))
    for layout in (Layout.STANDARD, Layout.COMPACT, Layout.BENCHMARK):
        narrow = tile.width_for(_content(style, layout))
        assert narrow == tile.width_for(_content(style, layout, wide=True))


@pytest.mark.parametrize(("theme_name", "style"), THEMES)
@pytest.mark.parametrize("scale", [75, 100, 200])
def test_auto_bar_shows_every_checked_metric(
    app: QApplication, theme_name: str, style: OverlayStyle, scale: int
) -> None:
    style = style.model_copy(update={"width_mode": WidthMode.AUTO})
    tile = TileStyle(tile_metrics(scale), resolve_style(style, scale))
    content = _content(style, Layout.BAR, wide=True)
    line = tile.bar_line(content, tile.width_for(content))
    assert theme_name
    assert "…" not in line
    assert line == tile.bar_line(content, 100_000)
    assert content.fps is not None and content.fps in line
    assert content.gpu_name is not None and content.gpu_name in line
    for row in (*content.frame_rows, *content.sensor_rows):
        assert row.value in line
    assert "game.exe" not in line


def test_bar_follows_the_plan_example(app: QApplication) -> None:
    style = OverlayStyle(width_mode=WidthMode.AUTO, label_style=LabelStyle.SHORT)
    tile = TileStyle(tile_metrics(100), resolve_style(style, 100))
    text = overlay_text(
        SensorSnapshot(gpu_temp_c=71.0, cpu_load_percent=45.0),
        process="game.exe",
        fps=144.0,
        frames=FrameStats(one_percent_low=98.0),
        label_style=LabelStyle.SHORT,
    )
    toggles = MetricToggles(
        graph=False,
        low_01=False,
        stutter=False,
        bound=False,
        pc_latency=False,
        gpu_name=False,
        vram=False,
        ram=False,
    )
    content = tile_content(text, layout_plan(Layout.BAR, toggles))
    line = tile.bar_line(content, tile.width_for(content))
    assert line.startswith("144 FPS · 1% 98 · CPU 45 %")


def test_bar_ignores_fixed_width(app: QApplication) -> None:
    fixed = OverlayStyle(width_mode=WidthMode.FIXED, width_px=280)
    auto = fixed.model_copy(update={"width_mode": WidthMode.AUTO})
    tile = TileStyle(tile_metrics(100), resolve_style(fixed, 100))
    auto_tile = TileStyle(tile_metrics(100), resolve_style(auto, 100))
    content = _content(fixed, Layout.BAR)
    width = tile.width_for(content)
    assert width > 280  # not cut to the fixed tile width
    assert width == auto_tile.width_for(content)
    assert "…" not in tile.bar_line(content, width)
    # The standard tile still keeps its fixed width.
    assert tile.width_for(_content(fixed, Layout.STANDARD)) == 280


def test_bar_wider_than_the_screen_is_cut_with_an_ellipsis(app: QApplication) -> None:
    tile = TileStyle(tile_metrics(100), resolve_style(OverlayStyle(), 100))
    content = _content(OverlayStyle(), Layout.BAR)
    assert tile.width_for(content, max_width=200) == 200
    assert tile.bar_line(content, 200).endswith("…")


def test_auto_bar_width_does_not_follow_live_values(app: QApplication) -> None:
    style = OverlayStyle(width_mode=WidthMode.AUTO)
    tile = TileStyle(tile_metrics(100), resolve_style(style, 100))
    narrow = _content(style, Layout.BAR)
    wide = _content(style, Layout.BAR, wide=True)
    assert tile.width_for(narrow) == tile.width_for(wide)
    assert tile.width_for(replace(narrow, fps="1")) == tile.width_for(wide)


def test_bar_is_one_line_with_a_short_sparkline(app: QApplication) -> None:
    style = OverlayStyle()
    tile = TileStyle(tile_metrics(100), resolve_style(style, 100))
    content = _content(style, Layout.BAR)
    no_graph = replace(content, graph=False)
    line = tile.height(no_graph) - 2 * tile.m.padding_y
    assert content.bar and content.graph and content.process is None
    assert line >= QFontMetrics(tile.fps_font).height()
    assert line >= QFontMetrics(tile.value_font).height()
    with_graph = tile.height(content) - 2 * tile.m.padding_y
    assert line <= with_graph <= max(line, min(tile.m.graph_height, round(line * 1.5)))
    width, height, bottom, _image = _paint_with_margin(tile, content)
    assert bottom == height
    assert width > 280  # the bar measures its own width, even with a fixed tile width


def test_row_height_follows_a_large_value_font(app: QApplication) -> None:
    style = OverlayStyle(value_pt=16, label_pt=11)
    tile = TileStyle(tile_metrics(100), resolve_style(style, 100))
    content = _content(style, Layout.STANDARD)
    fewer = replace(content, sensor_rows=content.sensor_rows[:-1])
    row = tile.height(content) - tile.height(fewer) - tile.m.row_gap
    assert row >= QFontMetrics(tile.value_font).height()
    assert row >= QFontMetrics(tile.row_font).height()


@pytest.mark.parametrize("layout", [Layout.COMPACT, Layout.BENCHMARK, Layout.STANDARD])
def test_fps_as_row_is_smaller_than_large_fps(app: QApplication, layout: Layout) -> None:
    def height(placement: FpsPlacement) -> int:
        style = OverlayStyle(fps_placement=placement)
        tile = TileStyle(tile_metrics(100), resolve_style(style, 100))
        _width, measured, bottom, _image = _paint_with_margin(tile, _content(style, layout))
        assert bottom == measured
        return measured

    assert height(FpsPlacement.ROW) < height(FpsPlacement.LARGE)


def test_fps_only_stays_large_as_a_row(app: QApplication) -> None:
    def height(placement: FpsPlacement) -> int:
        style = OverlayStyle(fps_placement=placement)
        tile = TileStyle(tile_metrics(100), resolve_style(style, 100))
        return tile.height(_content(style, Layout.FPS_ONLY))

    assert height(FpsPlacement.ROW) == height(FpsPlacement.LARGE)
