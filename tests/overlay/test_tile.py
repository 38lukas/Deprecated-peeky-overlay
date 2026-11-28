import os
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QApplication

from peeky.metrics import SensorSnapshot
from peeky.overlay.layouts import layout_plan, tile_content, tile_metrics
from peeky.overlay.style import resolve_style
from peeky.overlay.text import FrameStats, overlay_text
from peeky.overlay.tile import TileStyle
from peeky.settings import Layout, MetricToggles, OverlayStyle, WidthMode
from peeky.settings.themes import builtin_themes


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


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
    height = style.height(content)
    width = style.m.width
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    try:
        bottom = style.paint(painter, content, (width, height), ([16.7] * 50, [False] * 50, 240))
    finally:
        painter.end()
    assert bottom == height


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


@pytest.mark.parametrize(("theme_name", "style"), builtin_themes())
@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("scale", [75, 100, 200])
def test_themed_painted_height_matches_measured_height(
    app: QApplication, theme_name: str, style: OverlayStyle, layout: Layout, scale: int
) -> None:
    text = overlay_text(
        SensorSnapshot(gpu_name="RTX 4070", cpu_load_percent=12.0, gpu_temp_c=64.0),
        process="game.exe",
        fps=144.0,
        frames=FrameStats(one_percent_low=120.0, point_one_percent_low=90.0, stutters_per_minute=0),
    )
    content = tile_content(text, layout_plan(layout, MetricToggles(), style.metric_order))
    tile = TileStyle(tile_metrics(scale), resolve_style(style, scale))
    height = tile.height(content)
    width = tile.m.width
    assert theme_name
    assert width > 0 and height > 0
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    try:
        bottom = tile.paint(painter, content, (width, height), ([16.7] * 50, [False] * 50, 240))
    finally:
        painter.end()
    assert bottom == height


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
    bare = replace(content, order=())
    assert themed.height(content) == themed.height(bare)
    assert themed.height(bare) == legacy.height(bare)


def test_auto_width_does_not_follow_the_live_fps(app: QApplication) -> None:
    tile = TileStyle(tile_metrics(100), resolve_style(OverlayStyle(width_mode=WidthMode.AUTO), 100))

    def content(fps: str):
        text = overlay_text(SensorSnapshot(), process="Game.exe", fps=8.0)
        return tile_content(replace(text, fps=fps), layout_plan(Layout.FPS_ONLY, MetricToggles()))

    assert tile.width_for(content("1")) == tile.width_for(content("888"))
    assert tile.width_for(content("8")) == tile.width_for(content("888"))


def test_bar_height_is_one_line_and_not_the_graph(app: QApplication) -> None:
    text = overlay_text(
        SensorSnapshot(gpu_name="RTX 4070"),
        process="Game.exe",
        fps=144.0,
        frames=FrameStats(one_percent_low=98.0),
    )
    content = tile_content(text, layout_plan(Layout.BAR, MetricToggles()))
    tile = TileStyle(tile_metrics(100), resolve_style(OverlayStyle(), 100))
    line = QFontMetrics(tile.value_font).height()
    assert content.bar and content.graph and content.process == "Game.exe"
    assert tile.height(content) == 2 * tile.m.padding_y + line
    assert tile.m.graph_height > line
    height = tile.height(content)
    image = QImage(tile.m.width, height, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    try:
        bottom = tile.paint(
            painter, content, (tile.m.width, height), ([16.7] * 20, [False] * 20, 240)
        )
    finally:
        painter.end()
    assert bottom == height
