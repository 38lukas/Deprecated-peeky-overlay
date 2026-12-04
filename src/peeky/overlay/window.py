"""Overlay window: timer, settings, placement, dragging (M3, M4.4, M4.5).

A QTimer (``REFRESH_HZ``, 20 Hz) pulls the newest sensor snapshot and
frames and repaints only when the text changed or new frames arrived for a visible
graph. No second timer and no Qt signal per frame.
When the tile is not click-through, Ctrl+wheel changes the scale immediately and
``scale_changed`` fires 500 ms after the last notch.
The tile is as wide as ``TileStyle.width_for``, capped to the width of its screen area.
``FrameState`` computes the frame values, ``layouts`` decides what the layout shows,
``tile`` measures and paints it.

Placement (M4.5): the tile sits on the monitor of the target game. The capture status
carries the target's window handle; ``display.monitor_area`` asks Win32 for its monitor
(physical pixels) and ``display.match_screen`` finds the Qt screen showing it (logical
pixels), so per-monitor DPI is respected. Win32 is asked twice per second and right
after a target change, never per tick; the tile only moves when the area changes.
Without a target (or if no screen matches) the tile stays on the screen it is on.

Refresh rate (M9.1): the same check asks ``refresh_provider`` (``display.refresh_rate_hz``)
for the Hz of the target's monitor. Without a target, or when Win32 knows no rate, the
Qt screen's ``refreshRate()`` is the fallback, else ``None`` (60 Hz reference). The graph's
reference line sits at ``reference_frametime_ms(hz)``.

Painting (M8.9): ``RenderCache`` keeps the static layer of the tile as a pixmap; a
new area or another screen drops it. ``PaintTimer`` measures every ``paintEvent``
with ``time.perf_counter`` and logs mean and maximum every 10 s at debug level.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QMouseEvent, QPainter, QPaintEvent, QScreen, QWheelEvent
from PySide6.QtWidgets import QWidget

from peeky.capture.router import CaptureStatus
from peeky.display import (
    MonitorArea,
    PixelRect,
    ScreenInfo,
    match_screen,
    placement_rect,
    reference_frametime_ms,
)
from peeky.display.monitor import monitor_area
from peeky.display.refresh import refresh_rate_hz
from peeky.metrics import FrameSample, RingBuffer, SensorSnapshot
from peeky.overlay.coloring import apply_levels
from peeky.overlay.frame_state import GRAPH_FRAMES, REFRESH_HZ, FrameState
from peeky.overlay.layouts import (
    TileContent,
    layout_plan,
    stepped_scale,
    tile_content,
    tile_metrics,
)
from peeky.overlay.placement import free_position_from, tile_position
from peeky.overlay.render_cache import PaintTimer, RenderCache
from peeky.overlay.text import FrameStats, OverlayText, is_stale, overlay_text
from peeky.overlay.thresholds import Level, Thresholds
from peeky.overlay.tile import TileStyle
from peeky.settings import FreePosition, Settings

MONITOR_CHECK_MS = 500
SCALE_SAVE_DELAY_MS = 500
_WHEEL_NOTCH = 120  # angleDelta units per wheel notch
_THRESHOLDS = Thresholds()  # fixed; not a setting
_GPU_BAD_C = 83  # red temperature step (M8.4)
_CPU_BAD_C = 90
_OFFSET_PX = 24  # distance of the tile from its corner

_BASE_FLAGS = (
    Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.Tool
    # WS_EX_NOACTIVATE: clicking or dragging the tile never takes focus from the game.
    | Qt.WindowType.WindowDoesNotAcceptFocus
)


class FrameSource(Protocol):
    """What the overlay needs from the frame capture (``capture.FrameCapture``)."""

    ring: RingBuffer[FrameSample]

    def status(self) -> CaptureStatus: ...


def screen_info(screen: QScreen) -> ScreenInfo:
    g, a = screen.geometry(), screen.availableGeometry()
    return ScreenInfo(
        name=screen.name(),
        geometry=PixelRect(g.x(), g.y(), g.width(), g.height()),
        available=PixelRect(a.x(), a.y(), a.width(), a.height()),
        dpr=screen.devicePixelRatio(),
    )


class OverlayWindow(QWidget):
    """Frameless, always-on-top overlay tile; click-through unless dragging is enabled."""

    # Emitted when a drag ends: the new ``FreePosition`` on the tile's current monitor.
    # The tile keeps it until the next ``apply_settings``; saving is the caller's job.
    position_dragged = Signal(object)
    # Emitted 500 ms after the last Ctrl+wheel notch with the scale the tile shows.
    scale_changed = Signal(int)

    def __init__(
        self,
        snapshot_source: Callable[[], SensorSnapshot] = SensorSnapshot,
        frame_source: FrameSource | None = None,
        clock: Callable[[], float] = time.monotonic,
        settings: Settings | None = None,
        monitor_provider: Callable[[int], MonitorArea | None] = monitor_area,
        paint_timer: PaintTimer | None = None,
        refresh_provider: Callable[[int], int | None] = refresh_rate_hz,
    ) -> None:
        """``clock`` must be the clock that stamps snapshots and frames (``time.monotonic``).

        ``settings`` are applied except ``overlay_visible``: the caller shows the window.
        ``monitor_provider`` and ``refresh_provider`` replace Win32 in tests.
        ``paint_timer`` defaults to a ``PaintTimer`` on ``time.perf_counter``.
        """
        super().__init__()
        self.setWindowTitle("Peeky")
        self.setWindowFlags(_BASE_FLAGS | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self._snapshot_source = snapshot_source
        self._frame_source = frame_source
        self._clock = clock
        self._monitor_provider = monitor_provider
        self._refresh_provider = refresh_provider
        self._refresh_hz: float | None = None
        self._settings = settings or Settings()
        # Frame state, touched only by the UI timer.
        self._frame_state = FrameState()
        self._graph_frametimes: tuple[float, ...] = ()
        self._graph_stutters: tuple[bool, ...] = ()
        self._new_frames = False
        self._target_hwnd: int | None = None
        self._area: PixelRect | None = None  # logical rect the tile is placed in
        self._free_position: FreePosition | None = None
        self._drag_offset: QPoint | None = None
        self._levels: dict[str, Level] = {}
        self._render_cache = RenderCache()
        self._paint_timer = paint_timer or PaintTimer()
        self._screen_name: str | None = None

        self._timer = QTimer(self)
        self._timer.setInterval(round(1000 / REFRESH_HZ))
        self._timer.timeout.connect(self.refresh)
        self._monitor_timer = QTimer(self)
        self._monitor_timer.setInterval(MONITOR_CHECK_MS)
        self._monitor_timer.timeout.connect(self.check_monitor)
        self._wheel_rest = 0
        self._scale_timer = QTimer(self)
        self._scale_timer.setSingleShot(True)
        self._scale_timer.setInterval(SCALE_SAVE_DELAY_MS)
        self._scale_timer.timeout.connect(self._emit_scale)

        self._apply(self._settings, set_visibility=False)
        self._timer.start()
        self._monitor_timer.start()

    @property
    def text(self) -> OverlayText:
        return self._text

    @property
    def content(self) -> TileContent:
        return self._content

    @property
    def settings(self) -> Settings:
        return self._settings

    @property
    def refresh_hz(self) -> float | None:
        """Hz of the game's monitor (or the tile's screen); ``None`` if unknown."""
        return self._refresh_hz

    @property
    def click_through(self) -> bool:
        return bool(self.windowFlags() & Qt.WindowType.WindowTransparentForInput)

    # --- settings -------------------------------------------------------------------

    def apply_settings(self, settings: Settings) -> None:
        """Apply all display settings at once, including visibility. Takes effect now."""
        self._apply(settings, set_visibility=True)

    def _apply(self, settings: Settings, set_visibility: bool) -> None:
        self._settings = settings
        self._free_position = settings.free_position
        self._levels = {}
        self._plan = layout_plan(settings.layout)
        self._style = TileStyle(tile_metrics(settings.scale_percent))
        self._style.reference_ms = reference_frametime_ms(self._refresh_hz)
        self.setWindowOpacity(settings.opacity)
        self._text = self._current_text()
        self._content = tile_content(self._text, self._plan)
        self._resize()
        self.check_monitor(force=True)
        self.set_click_through(settings.click_through)
        if set_visibility:
            self.setVisible(settings.overlay_visible)
        self.update()

    def set_click_through(self, enabled: bool) -> None:
        """Let clicks pass to the game (``True``) or make the tile draggable (``False``).

        Qt applies a changed window flag only when the window is shown again, so a visible
        window is re-shown; ``WA_ShowWithoutActivating`` and ``WindowDoesNotAcceptFocus``
        keep the game focused.
        """
        if self.click_through == enabled:
            return
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
        if enabled:
            self.unsetCursor()
        else:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        if was_visible:
            self.show()
            self._place()

    # --- timer ----------------------------------------------------------------------

    def refresh(self) -> None:
        """Pull the newest data; repaint if text, graph or levels changed.

        A colour level lives on the text, so a level change repaints when the strings
        did not.
        """
        hwnd_before = self._target_hwnd
        text = self._current_text()
        if self._target_hwnd != hwnd_before:
            self.check_monitor()
        new_frames = self._new_frames and self._plan.graph
        if text == self._text and not new_frames:
            return
        self._text = text
        self._content = tile_content(text, self._plan)
        if (self._tile_width(), self._window_height()) != (self.width(), self.height()):
            self._resize()
        self.update()

    def _current_text(self) -> OverlayText:
        now = self._clock()
        process: str | None = None
        fps: float | None = None
        stats: FrameStats | None = None
        snapshot = self._snapshot_source()
        source = self._frame_source
        if source is not None:
            status = source.status()
            process = status.target_name
            self._target_hwnd = status.target_hwnd
            update = self._frame_state.update(status, source.ring, now)
            fps, stats = update.fps, update.stats
            self._new_frames = update.new_frames
            self._graph_frametimes = update.graph_frametimes
            self._graph_stutters = update.graph_stutters
        # A sensor reading older than 3 s is missing for the colour levels, as on the tile.
        stale = is_stale(snapshot, now)
        low = None if stats is None else stats.one_percent_low
        text = overlay_text(snapshot, now=now, process=process, fps=fps, frames=stats)
        stutters = None if stats is None else stats.stutters_per_minute
        text, self._levels = apply_levels(
            text,
            fps=fps,
            low=low,
            stutters_per_minute=None if stutters is None else float(stutters),
            gpu_temp_c=None if stale else snapshot.gpu_temp_c,
            cpu_temp_c=None if stale else snapshot.cpu_temp_c,
            thresholds=_THRESHOLDS,
            gpu_bad_c=_GPU_BAD_C,
            cpu_bad_c=_CPU_BAD_C,
            previous=self._levels,
        )
        return text

    # --- placement ------------------------------------------------------------------

    def check_monitor(self, force: bool = False) -> None:
        """Find the area to place the tile in; re-place only if it changed (or ``force``).

        Also reads the monitor's refresh rate (M9.1), in the same 2x/s rhythm.
        """
        hwnd = self._target_hwnd
        area = self._monitor_provider(hwnd) if hwnd else None
        screens = QGuiApplication.screens()
        infos = [screen_info(s) for s in screens]
        index = match_screen(area, infos) if area is not None else None
        if area is not None and index is not None:
            rect = placement_rect(infos[index], area.covers_monitor)
            shown_on: QScreen | None = screens[index]
        else:
            shown_on = self.screen() or QGuiApplication.primaryScreen()
            rect = placement_rect(screen_info(shown_on), covers_monitor=False)
        hz = self._refresh_provider(hwnd) if hwnd else None
        self._set_refresh_hz(hz if hz else _screen_hz(shown_on))
        screen = self.screen()
        screen_name = screen.name() if screen is not None else None
        if screen_name != self._screen_name:
            # Another monitor may have another DPI: drop the cached static layer.
            self._screen_name = screen_name
            self._render_cache.clear()
        if force or rect != self._area:
            self._area = rect
            self._render_cache.clear()
            self._resize()  # the width is capped to the area

    def _set_refresh_hz(self, hz: float | None) -> None:
        """New Hz: move the graph's reference line."""
        if hz == self._refresh_hz:
            return
        self._refresh_hz = hz
        self._style.reference_ms = reference_frametime_ms(hz)
        self.update()

    def _place(self) -> None:
        if self._area is None or self._drag_offset is not None:
            return
        s = self._settings
        x, y = tile_position(
            self._area,
            (self.width(), self.height()),
            s.corner,
            _OFFSET_PX,
            self._free_position,
        )
        if (x, y) != (self.x(), self.y()):
            self.move(x, y)

    def _tile_width(self) -> int:
        """``width_for``, never wider than the screen area."""
        max_width = self._area.w if self._area is not None else None
        return self._style.width_for(max_width=max_width)

    def _window_height(self) -> int:
        return self._style.height(self._content)

    def _resize(self) -> None:
        self.setFixedSize(self._tile_width(), self._window_height())
        self._place()

    # --- dragging (only while not click-through) ------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self.click_through:
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is None or event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        self._drag_offset = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        rect = self._drag_area()
        if rect != self._area:
            self._area = rect
            self.setFixedSize(self._tile_width(), self._window_height())
        position = free_position_from(rect, (self.width(), self.height()), self.x(), self.y())
        self._free_position = position
        self._place()  # clamps a tile dragged partly off the screen
        event.accept()
        self.position_dragged.emit(position)

    def _drag_area(self) -> PixelRect:
        """Area of the monitor under the tile's centre after a drag."""
        center = self.frameGeometry().center()
        a = self._area
        if a is not None and a.x <= center.x() < a.x + a.w and a.y <= center.y() < a.y + a.h:
            return a
        screen = QGuiApplication.screenAt(center) or self.screen()
        return placement_rect(screen_info(screen), covers_monitor=False)

    # --- Ctrl+wheel scale (only while not click-through) ----------------------------

    def wheelEvent(self, event: QWheelEvent) -> None:
        ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if self.click_through or not ctrl:
            super().wheelEvent(event)
            return
        event.accept()
        # High-resolution wheels send fractions of a notch; collect them.
        self._wheel_rest += event.angleDelta().y()
        steps = int(self._wheel_rest / _WHEEL_NOTCH)
        if steps == 0:
            return
        self._wheel_rest -= steps * _WHEEL_NOTCH
        self.set_scale(stepped_scale(self._settings.scale_percent, steps))

    def set_scale(self, scale_percent: int) -> None:
        """Show ``scale_percent`` now and emit ``scale_changed`` 500 ms after the last call."""
        if scale_percent != self._settings.scale_percent:
            settings = self._settings.model_copy(update={"scale_percent": scale_percent})
            self._settings = settings
            self._style = TileStyle(tile_metrics(scale_percent))
            self._style.reference_ms = reference_frametime_ms(self._refresh_hz)
            self._resize()
            self.update()
        self._scale_timer.start()

    def _emit_scale(self) -> None:
        self.scale_changed.emit(self._settings.scale_percent)

    # --- painting -------------------------------------------------------------------

    def paintEvent(self, _event: QPaintEvent) -> None:
        started = self._paint_timer.start()
        painter = QPainter(self)
        try:
            graph = (self._graph_frametimes, self._graph_stutters, GRAPH_FRAMES)
            tile = (self._tile_width(), self._window_height())
            self._render_cache.paint(painter, self._style, self._content, tile, graph)
        finally:
            painter.end()
        self._paint_timer.stop(started)


def _screen_hz(screen: QScreen | None) -> float | None:
    """Qt's refresh rate of ``screen``; ``None`` when Qt reports nothing usable."""
    if screen is None:
        return None
    hz = screen.refreshRate()
    return hz if hz > 0 else None
