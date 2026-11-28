import os
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from peeky.metrics import SensorSnapshot
from peeky.overlay.layouts import layout_plan, tile_content, tile_metrics
from peeky.overlay.text import FrameStats, overlay_text
from peeky.overlay.tile import TileStyle
from peeky.settings import Layout, MetricToggles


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
