import math
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from peeky.display import PixelRect
from peeky.metrics import BoundState, SensorSnapshot
from peeky.overlay import OverlayWindow
from peeky.overlay.coloring import apply_levels
from peeky.overlay.layouts import TileContent, layout_plan, tile_content, tile_metrics
from peeky.overlay.render_cache import LruCache, PaintTimer, RenderCache
from peeky.overlay.text import FrameStats, overlay_text
from peeky.overlay.thresholds import Thresholds
from peeky.overlay.tile import TileStyle
from peeky.settings import Layout

# The offscreen platform has only box glyphs. ``test_real_fonts`` runs the pixel
# tests again in a child process with the Windows fonts and this flag set.
REAL_FONTS = os.environ.get("PEEKY_TEST_REAL_FONTS") == "1"
WINDOWS_FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
# 40 ms lifts the scale, so the reference line moves; the calm graph keeps it fixed.
MOVING = ([16.7] * 50 + [40.0], [False] * 50 + [True], 240)
CALM = ([16.7] * 60, [False] * 60, 240)

_Graph = tuple[Sequence[float], Sequence[bool], int]


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _content(layout: Layout, fps: float = 144.0) -> TileContent:
    """Every row present, with colour levels like the live overlay."""
    snapshot = SensorSnapshot(
        gpu_name="RTX 4070",
        cpu_load_percent=40.0,
        cpu_temp_c=88.0,
        gpu_load_percent=97.0,
        gpu_temp_c=81.0,
        gpu_clock_mhz=2100.0,
        vram_used_gb=2.2,
        vram_total_gb=8.0,
        ram_used_gb=12.5,
        ram_total_gb=32.0,
    )
    frames = FrameStats(
        one_percent_low=fps * 0.6,
        point_one_percent_low=fps * 0.4,
        stutters_per_minute=4,
        bound=BoundState.GPU,
        pc_latency_ms=21.0,
    )
    text = overlay_text(snapshot, process="game.exe", fps=fps, frames=frames)
    text, _levels = apply_levels(
        text,
        fps=fps,
        low=fps * 0.6,
        stutters_per_minute=4.0,
        gpu_temp_c=81.0,
        cpu_temp_c=88.0,
        thresholds=Thresholds(),
        gpu_bad_c=83.0,
        cpu_bad_c=90.0,
        previous={},
    )
    return tile_content(text, layout_plan(layout))


def _tile(scale: int = 100) -> TileStyle:
    return TileStyle(tile_metrics(scale))


def _render(
    tile: TileStyle,
    content: TileContent,
    graph: _Graph,
    dpr: float = 1.0,
    cache: RenderCache | None = None,
    size: tuple[int, int] | None = None,
) -> QImage:
    width, height = size or (tile.width_for(), tile.height(content))
    image = QImage(
        math.ceil(width * dpr),
        math.ceil(height * dpr),
        QImage.Format.Format_ARGB32_Premultiplied,
    )
    image.setDevicePixelRatio(dpr)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        if cache is None:
            bottom = tile.paint(painter, content, (width, height), graph)
        else:
            bottom = cache.paint(painter, tile, content, (width, height), graph)
    finally:
        painter.end()
    assert bottom == tile.height(content)
    return image


def _assert_cached_equals_uncached(layout: Layout, scale: int, dpr: float, graph: _Graph) -> None:
    tile = _tile(scale)
    cache = RenderCache()
    first = _content(layout, fps=144.0)
    assert _render(tile, first, graph, dpr, cache) == _render(tile, first, graph, dpr)
    # A new value reuses the pixmap and still gives the uncached pixels.
    second = _content(layout, fps=52.0)
    size = (tile.width_for(), tile.height(first))
    if (tile.width_for(), tile.height(second)) == size:
        cached = _render(tile, second, graph, dpr, cache)
        assert cached == _render(tile, second, graph, dpr)


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("scale", [100, 200])
@pytest.mark.parametrize("dpr", [1.0, 1.5, 2.0])
@pytest.mark.parametrize("graph", [MOVING, CALM], ids=["moving", "calm"])
def test_cached_paint_is_pixel_identical(
    app: QApplication, layout: Layout, scale: int, dpr: float, graph: _Graph
) -> None:
    _assert_cached_equals_uncached(layout, scale, dpr, graph)


def test_new_value_keeps_the_pixmap(app: QApplication) -> None:
    tile = _tile()
    cache = RenderCache()
    first = _content(Layout.STANDARD, fps=144.0)
    size = (tile.width_for(), tile.height(first))
    _render(tile, first, CALM, cache=cache, size=size)
    _render(tile, _content(Layout.STANDARD, fps=25.0), CALM, cache=cache, size=size)
    _render(tile, first, ([16.0] * 30, [False] * 30, 240), cache=cache, size=size)
    assert cache.builds == 1
    assert len(cache) == 1


def test_new_tile_drops_the_pixmap(app: QApplication) -> None:
    cache = RenderCache()
    content = _content(Layout.STANDARD)
    _render(_tile(), content, CALM, cache=cache)
    _render(_tile(), content, CALM, cache=cache)
    assert cache.builds == 2
    assert len(cache) == 1


def test_new_dpi_drops_the_pixmap(app: QApplication) -> None:
    tile = _tile()
    cache = RenderCache()
    content = _content(Layout.STANDARD)
    _render(tile, content, CALM, 1.0, cache)
    _render(tile, content, CALM, 2.0, cache)
    assert cache.builds == 2


def test_new_size_drops_the_pixmap(app: QApplication) -> None:
    tile = _tile()
    cache = RenderCache()
    content = _content(Layout.STANDARD)
    width, height = tile.width_for(), tile.height(content)
    _render(tile, content, CALM, cache=cache, size=(width, height))
    _render(tile, content, CALM, cache=cache, size=(width + 10, height))
    assert cache.builds == 2


def test_clear_drops_the_pixmap(app: QApplication) -> None:
    tile = _tile()
    cache = RenderCache()
    content = _content(Layout.STANDARD)
    _render(tile, content, CALM, cache=cache)
    cache.clear()
    assert len(cache) == 0
    _render(tile, content, CALM, cache=cache)
    assert cache.builds == 2


def test_moving_reference_line_is_not_static(app: QApplication) -> None:
    """Both graph states are cached once; switching back paints nothing new."""
    tile = _tile()
    cache = RenderCache()
    content = _content(Layout.STANDARD)
    for graph in (CALM, MOVING, CALM, MOVING):
        _render(tile, content, graph, cache=cache)
    assert cache.builds == 2


def test_lru_keeps_the_newest_entries() -> None:
    cache: LruCache[int, str] = LruCache(2)
    cache.put(1, "a")
    cache.put(2, "b")
    assert cache.get(1) == "a"  # 1 is now the newest
    cache.put(3, "c")
    assert 2 not in cache
    assert (cache.get(1), cache.get(3)) == ("a", "c")
    with pytest.raises(ValueError):
        LruCache(0)


@pytest.mark.skipif(REAL_FONTS, reason="already the child process")
@pytest.mark.skipif(not WINDOWS_FONTS.is_dir(), reason="needs the Windows fonts")
def test_real_fonts() -> None:
    """Pixel identity with real fonts (child pytest)."""
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PEEKY_TEST_REAL_FONTS="1")
    env["QT_QPA_FONTDIR"] = str(WINDOWS_FONTS)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            __file__,
            "-k",
            "pixel_identical",
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-2000:]


def test_paint_timer_logs_mean_and_max_after_ten_seconds() -> None:
    now = [0.0]
    lines: list[str] = []
    timer = PaintTimer(clock=lambda: now[0], log=lines.append)
    for start, duration in ((0.0, 0.001), (5.0, 0.003), (9.0, 0.002)):
        now[0] = start
        started = timer.start()
        now[0] = start + duration
        timer.stop(started)
    assert lines == []
    now[0] = 10.0
    started = timer.start()
    now[0] = 10.002
    timer.stop(started)
    assert len(lines) == 1
    assert "Mittel 2.000 ms" in lines[0]
    assert "Maximum 3.000 ms" in lines[0]
    assert "4 Bilder" in lines[0]
    # The next window starts empty.
    now[0] = 15.0
    timer.stop(14.9995)
    assert len(lines) == 1


def test_window_uses_the_cache_and_drops_it_on_a_monitor_change(app: QApplication) -> None:
    lines: list[str] = []
    now = [0.0]
    timer = PaintTimer(clock=lambda: now[0], log=lines.append)
    overlay = OverlayWindow(monitor_provider=lambda _hwnd: None, paint_timer=timer)
    overlay.grab()
    overlay.grab()
    cache = overlay._render_cache
    assert cache.builds == 1
    assert len(cache) == 1
    overlay._area = PixelRect(9999, 0, 10, 10)  # the tile sat somewhere else
    overlay.check_monitor()
    assert len(cache) == 0
    now[0] = 11.0
    overlay.grab()
    assert cache.builds == 2
    assert len(lines) == 1 and lines[0].startswith("paintEvent: Mittel")


def test_new_reference_frametime_keeps_cached_and_uncached_equal(app: QApplication) -> None:
    """M9.1: a fixed reference line always sits at 1 / 1,25 of the height, so another Hz
    keeps the static layer; the series is scaled in the dynamic pass. A moving line is
    dynamic anyway. Either way cached and uncached pixels stay the same."""
    tile = _tile()
    cache = RenderCache()
    content = _content(Layout.STANDARD)
    calm = ([5.0] * 60, [False] * 60, 240)  # under the line at 60 and at 144 Hz
    at_60 = _render(tile, content, calm, cache=cache)
    tile.reference_ms = 1000.0 / 144.0
    at_144 = _render(tile, content, calm, cache=cache)
    assert cache.builds == 1
    assert at_144 != at_60  # the series is drawn against the new scale
    assert at_144 == _render(tile, content, calm)  # uncached path agrees
    # 10 ms is calm at 60 Hz but lifts the scale at 144 Hz: the line starts to move.
    lifted = ([10.0] * 60, [False] * 60, 240)
    assert _render(tile, content, lifted, cache=cache) == _render(tile, content, lifted)
