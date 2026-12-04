import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QApplication

from peeky.metrics import BoundState, SensorSnapshot
from peeky.overlay.layouts import TileContent, layout_plan, tile_content, tile_metrics
from peeky.overlay.text import FrameStats, OverlayText, overlay_text
from peeky.overlay.tile import (
    TILE_BAD,
    TILE_BG,
    TILE_GOOD,
    TILE_LABEL,
    TILE_TEXT,
    TILE_WARN,
    TileStyle,
)
from peeky.settings import Layout

GRAPH = ([16.7] * 50 + [40.0], [False] * 50 + [True], 240)
MARGIN = 24


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _text(*, wide: bool = False) -> OverlayText:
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
    )


def _content(layout: Layout, *, wide: bool = False) -> TileContent:
    plan = layout_plan(layout)
    return tile_content(_text(wide=wide), plan)


def _paint_with_margin(tile: TileStyle, content: TileContent) -> tuple[int, int, int, QImage]:
    """Paint at the measured size into a larger transparent image."""
    width, height = tile.width_for(), tile.height(content)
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
    content = tile_content(text, layout_plan(layout))
    style = TileStyle(tile_metrics(scale))
    width, height, bottom, image = _paint_with_margin(style, content)
    assert bottom == height
    assert _blank(image, width, 0, MARGIN, height + MARGIN)
    assert _blank(image, 0, height, width + MARGIN, MARGIN)


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("scale", [75, 100, 200])
def test_painted_size_matches_measured_size(app: QApplication, layout: Layout, scale: int) -> None:
    """Nothing is painted right of the measured width or below the measured height."""
    tile = TileStyle(tile_metrics(scale))
    content = _content(layout, wide=True)
    width, height, bottom, image = _paint_with_margin(tile, content)
    assert width > 0 and height > 0
    assert bottom == height
    assert _blank(image, width, 0, MARGIN, height + MARGIN)
    assert _blank(image, 0, height, width + MARGIN, MARGIN)


def test_fixed_look(app: QApplication) -> None:
    assert TILE_BG.getRgb() == (20, 22, 28, 220)
    assert TILE_TEXT.getRgb() == (240, 242, 245, 255)
    assert TILE_LABEL.getRgb() == (150, 156, 168, 255)
    assert TILE_GOOD.getRgb() == (120, 200, 160, 255)
    assert TILE_WARN.getRgb() == (235, 200, 90, 255)
    assert TILE_BAD.getRgb() == (240, 80, 80, 255)
    tile = TileStyle(tile_metrics(100))
    assert (tile.m.width, tile.m.graph_height) == (280, 52)
    assert (tile.m.padding_x, tile.m.padding_y, tile.m.radius) == (16, 12, 10)
    assert tile.value_font.family() == "Segoe UI"
    assert tile.value_font.weight() == QFont.Weight.DemiBold
    assert tile.row_font.weight() == QFont.Weight.Normal


def test_default_columns_keep_the_m4_look_when_the_labels_fit(app: QApplication) -> None:
    tile = TileStyle(tile_metrics(100))
    labels = QFontMetrics(tile.row_font)
    gap = tile.m.label_gap
    widest_frame = max(
        labels.horizontalAdvance(text)
        for text in (
            "1%-Low",
            "0,1%-Low",
            "Stotterer",
            "Limit",
            "PC-Latenz",
            "GPU-Temp",
        )
    )
    if widest_frame + gap <= 76:
        assert tile.m.frame_label_width == 76
    if labels.horizontalAdvance("VRAM") + gap <= 52:
        assert tile.m.label_width == 52
    assert tile.m.frame_label_width >= 76
    assert tile.m.label_width >= 52


@pytest.mark.parametrize("scale", [75, 100, 200])
def test_label_columns_fit_the_measured_labels(app: QApplication, scale: int) -> None:
    tile = TileStyle(tile_metrics(scale))
    text = _text()
    labels = QFontMetrics(tile.row_font)
    frame = [row.label for row in (*text.frame_rows, text.gpu_temp)]
    sensor = [row.label for row in text.rows]
    for label in frame:
        assert labels.horizontalAdvance(label) < tile.m.frame_label_width
    for label in sensor:
        assert labels.horizontalAdvance(label) < tile.m.label_width
