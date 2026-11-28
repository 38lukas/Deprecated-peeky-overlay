"""Appearance preview draws like the overlay window (M8.7). Qt offscreen."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from peeky.dialogs.preview import PreviewPane, PreviewWidget
from peeky.overlay.layouts import tile_metrics
from peeky.overlay.style import resolve_style
from peeky.overlay.text import MISSING
from peeky.overlay.tile import TileStyle
from peeky.settings import Layout, MetricToggles, OverlayStyle, Settings, WidthMode


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def test_preview_uses_layout_checks_and_scale_from_the_context(app: QApplication) -> None:
    view = PreviewWidget()
    small = view.tile_size()
    view.set_context(Settings(layout=Layout.STANDARD, scale_percent=200))
    big = view.tile_size()
    assert big[0] > small[0] and big[1] > small[1]
    expected = TileStyle(tile_metrics(200), resolve_style(OverlayStyle(), 200))
    assert view.tile.m.width == expected.m.width
    assert view.tile_size() == (expected.width_for(view.content), expected.height(view.content))

    view.set_context(Settings(layout=Layout.FPS_ONLY))
    assert view.content.graph is False
    assert view.content.sensor_rows == ()

    view.set_context(Settings(metrics=MetricToggles(vram=False, ram=False)))
    keys = {row.key for row in view.content.sensor_rows}
    assert "vram" not in keys and "ram" not in keys


def test_preview_carries_opacity_and_limits(app: QApplication) -> None:
    view = PreviewWidget()
    view.set_context(Settings(opacity=0.4, gpu_temp_limit_c=70))
    view.set_style(OverlayStyle(corner_radius_px=7))
    assert view.settings.opacity == 0.4
    assert view.settings.gpu_temp_limit_c == 70
    assert view.settings.style.corner_radius_px == 7


def test_preview_shows_all_sample_values_and_levels(app: QApplication) -> None:
    view = PreviewWidget()
    rows = {row.key: row for row in (*view.content.frame_rows, *view.content.sensor_rows)}
    for key in ("low_1", "low_01", "stutter", "bound", "pc_latency", "cpu", "gpu", "vram", "ram"):
        assert key in rows, key
        assert MISSING not in rows[key].value, key
    # Default thresholds colour the FPS number, as in the overlay.
    assert view.content.fps_level is not None
    view.set_style(OverlayStyle(fps_bad_enabled=False, fps_warn_enabled=False))
    assert view.content.fps_level is None


def test_preview_never_cuts_off_a_wide_tile(app: QApplication) -> None:
    pane = PreviewPane()
    pane.set_style(OverlayStyle(width_mode=WidthMode.FIXED, width_px=600))
    pane.set_context(Settings(scale_percent=200))
    width, height = pane.view.tile_size()
    assert width >= 600
    minimum = pane.view.minimumSize()
    assert minimum.width() >= width and minimum.height() >= height
    assert pane.scroll.widget() is pane.view
