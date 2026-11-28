import os
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from peeky.overlay.graph import (
    DEFAULT_GRAPH_COLORS,
    GRAPH_FRAMES,
    REFERENCE_HEADROOM,
    REFERENCE_MS,
    GraphColors,
    GraphGeometry,
    Rect,
    Tone,
    draw_frame_graph,
    graph_geometry,
    tone_for,
)
from peeky.settings import GraphStyle

RECT = Rect(10.0, 20.0, 239.0, 50.0)  # 1 px per slot, bottom at y = 70


def test_highest_value_on_top_and_zero_at_bottom() -> None:
    g = graph_geometry([10.0, 50.0, 20.0], [False] * 3, RECT)
    assert g.scale_ms == 50.0
    ys = [y for _, y in g.points]
    assert ys[1] == pytest.approx(RECT.y)  # max at the top edge
    assert ys[0] == pytest.approx(RECT.y + RECT.h * (1 - 10 / 50))
    assert all(RECT.y <= y <= RECT.y + RECT.h for y in ys)


def test_newest_frame_at_right_edge() -> None:
    g = graph_geometry([10.0, 20.0], [False, False], RECT)
    assert g.points[-1][0] == pytest.approx(RECT.x + RECT.w)
    assert g.points[0][0] == pytest.approx(RECT.x + RECT.w - 1)


def test_reference_line_position() -> None:
    g = graph_geometry([10.0, 40.0], [False, False], RECT)
    assert g.reference_y == pytest.approx(RECT.y + RECT.h * (1 - REFERENCE_MS / 40.0))


def test_scale_keeps_reference_line_visible() -> None:
    g = graph_geometry([5.0, 6.0], [False, False], RECT)
    assert g.scale_ms == pytest.approx(REFERENCE_MS * REFERENCE_HEADROOM)
    assert g.reference_y > RECT.y  # below the top edge


@pytest.mark.parametrize(
    ("ms", "tone"), [(10.0, Tone.CALM), (25.0, Tone.WARN), (50.0, Tone.BAD), (33.3, Tone.WARN)]
)
def test_tones(ms: float, tone: Tone) -> None:
    assert tone_for(ms) is tone


def test_tones_per_point() -> None:
    g = graph_geometry([10.0, 25.0, 50.0], [False] * 3, RECT)
    assert g.tones == (Tone.CALM, Tone.WARN, Tone.BAD)


def test_stutter_marks_at_right_indices() -> None:
    flags = [False, True, False, False, True]
    g = graph_geometry([10.0] * 5, flags, RECT)
    assert g.stutter_indices == (1, 4)
    assert g.stutter_xs == (g.points[1][0], g.points[4][0])


def test_empty_is_fine() -> None:
    g = graph_geometry([], [], RECT)
    assert g.points == () and g.tones == () and g.stutter_xs == ()
    assert RECT.y < g.reference_y < RECT.y + RECT.h


def test_only_newest_240() -> None:
    frametimes = [100.0] * 10 + [10.0] * GRAPH_FRAMES
    flags = [True] * 10 + [False] * GRAPH_FRAMES
    g = graph_geometry(frametimes, flags, RECT)
    assert len(g.points) == GRAPH_FRAMES
    assert g.scale_ms < 100.0  # the old slow frames are gone
    assert g.stutter_indices == ()
    assert g.points[0][0] == pytest.approx(RECT.x)


def test_length_mismatch_raises() -> None:
    with pytest.raises(ValueError):
        graph_geometry([10.0], [], RECT)


@pytest.mark.parametrize("frametimes", [[], [10.0], [10.0, 25.0, 50.0, 12.0]])
def test_draw_runs_on_image(frametimes: list[float]) -> None:
    _app = QApplication.instance() or QApplication([])
    image = QImage(300, 100, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    flags = [i == 2 for i in range(len(frametimes))]
    draw_frame_graph(painter, graph_geometry(frametimes, flags, RECT))
    painter.end()
    assert image.pixel(100, 60) != 0  # background filled


def _paint(geometry: GraphGeometry, colors: GraphColors) -> QImage:
    image = QImage(160, 120, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    draw_frame_graph(painter, geometry, colors)
    painter.end()
    return image


def _pure_blue_on_segment(image: QImage, geometry: GraphGeometry) -> tuple[int, int] | None:
    (x0, y0), (x1, y1) = geometry.points
    for step in range(41):
        t = step / 40
        x = round(x0 + (x1 - x0) * t)
        y = round(y0 + (y1 - y0) * t)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                px, py = x + dx, y + dy
                if not (0 <= px < image.width() and 0 <= py < image.height()):
                    continue
                color = image.pixelColor(px, py)
                if (color.red(), color.green(), color.blue(), color.alpha()) == (0, 0, 255, 255):
                    return px, py
    return None


def test_bad_segment_uses_palette_bad_color() -> None:
    _app = QApplication.instance() or QApplication([])
    rect = Rect(0.0, 0.0, 100.0, 80.0)
    geometry = graph_geometry([40.0, 80.0], [False, False], rect, frames=2)
    assert geometry.tones == (Tone.BAD, Tone.BAD)
    blue = replace(DEFAULT_GRAPH_COLORS, bad=QColor(0, 0, 255))
    painted = _paint(geometry, blue)
    spot = _pure_blue_on_segment(painted, geometry)
    assert spot is not None
    default = _paint(geometry, DEFAULT_GRAPH_COLORS).pixelColor(*spot)
    assert (default.red(), default.green(), default.blue()) != (0, 0, 255)


def test_bars_use_a_custom_bad_color_and_hidden_reference_does_not_throw() -> None:
    _app = QApplication.instance() or QApplication([])
    rect = Rect(0.0, 0.0, 100.0, 80.0)
    geometry = graph_geometry([80.0], [False], rect, frames=2)
    assert geometry.tones == (Tone.BAD,)
    blue = replace(DEFAULT_GRAPH_COLORS, bad=QColor(0, 0, 255))
    image = QImage(160, 120, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    draw_frame_graph(
        painter,
        geometry,
        blue,
        style=GraphStyle.BARS,
        show_reference=False,
        show_stutter_marks=False,
    )
    painter.end()
    found = any(
        image.pixelColor(x, y).getRgb() == (0, 0, 255, 255)
        for y in range(image.height())
        for x in range(image.width())
    )
    assert found
    # The default line call stays valid with the reference switched off.
    painter = QPainter(image)
    draw_frame_graph(painter, geometry, show_reference=False)
    painter.end()


def test_default_graph_colors_match_peeky() -> None:
    assert DEFAULT_GRAPH_COLORS.good.getRgb() == (120, 200, 160, 255)
    assert DEFAULT_GRAPH_COLORS.warn.getRgb() == (235, 200, 90, 255)
    assert DEFAULT_GRAPH_COLORS.bad.getRgb() == (240, 80, 80, 255)
    assert DEFAULT_GRAPH_COLORS.reference.getRgb() == (200, 205, 215, 90)
    assert DEFAULT_GRAPH_COLORS.fill.getRgb() == (255, 255, 255, 14)
    assert DEFAULT_GRAPH_COLORS.stutter.getRgb() == DEFAULT_GRAPH_COLORS.bad.getRgb()


def test_graph_length_parameter() -> None:
    g = graph_geometry([10.0] * 100, [False] * 100, Rect(0.0, 0.0, 59.0, 10.0), frames=60)
    assert len(g.points) == 60
    assert g.points[0][0] == pytest.approx(0.0)
    assert g.points[-1][0] == pytest.approx(59.0)
    with pytest.raises(ValueError):
        graph_geometry([], [], RECT, frames=1)
