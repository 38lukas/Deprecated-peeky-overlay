"""Overlay window: timer, settings, placement, dragging (M3, M4.4, M4.5).

A QTimer (``Settings.refresh_hz``, default 20 Hz) pulls the newest sensor snapshot and
frames and repaints only when the text changed or new frames arrived for a visible graph.
The same tick asks the optional benchmark banner and may draw the countdown, a status
line or the session summary. That layout is temporary: the saved plan stays put.
No Qt signal per frame or per sensor reading. ``FrameState`` computes the frame values,
``layouts`` decides what the layout shows, ``tile`` measures and paints it.

Placement (M4.5): the tile sits on the monitor of the target game. The capture status
carries the target's window handle; ``display.monitor_area`` asks Win32 for its monitor
(physical pixels) and ``display.match_screen`` finds the Qt screen showing it (logical
pixels), so per-monitor DPI is respected. Win32 is asked twice per second and right
after a target change, never per tick; the tile only moves when the area changes.
Without a target (or if no screen matches) the tile stays on the screen it is on.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from typing import Protocol

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QMouseEvent, QPainter, QPaintEvent, QScreen
from PySide6.QtWidgets import QWidget

from peeky.capture.router import CaptureStatus
from peeky.display import MonitorArea, PixelRect, ScreenInfo, match_screen, placement_rect
from peeky.display.monitor import monitor_area
from peeky.metrics import FrameSample, RingBuffer, SensorSnapshot
from peeky.overlay.frame_state import FrameState
from peeky.overlay.layouts import (
    COUNTDOWN_PLAN,
    SUMMARY_PLAN,
    LayoutPlan,
    TileContent,
    layout_plan,
    tile_content,
    tile_metrics,
)
from peeky.overlay.placement import free_position_from, tile_position
from peeky.overlay.text import (
    FrameStats,
    OverlayText,
    countdown_text,
    overlay_text,
    recording_status,
    summary_text,
)
from peeky.overlay.tile import TileStyle
from peeky.recording.benchmark import BenchmarkBanner, Phase
from peeky.settings import FreePosition, Settings

MONITOR_CHECK_MS = 500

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

    def __init__(
        self,
        snapshot_source: Callable[[], SensorSnapshot] = SensorSnapshot,
        frame_source: FrameSource | None = None,
        clock: Callable[[], float] = time.monotonic,
        settings: Settings | None = None,
        monitor_provider: Callable[[int], MonitorArea | None] = monitor_area,
        banner_source: Callable[[float], BenchmarkBanner | None] | None = None,
    ) -> None:
        """``clock`` must be the clock that stamps snapshots and frames (``time.monotonic``).

        ``settings`` are applied except ``overlay_visible``: the caller shows the window.
        ``monitor_provider`` replaces Win32 in tests.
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
        self._banner_source = banner_source
        self._settings = settings or Settings()
        # Frame state, touched only by the UI timer.
        self._frame_state = FrameState(self._settings.graph_frames, self._settings.refresh_hz)
        self._graph_frametimes: tuple[float, ...] = ()
        self._graph_stutters: tuple[bool, ...] = ()
        self._new_frames = False
        self._target_hwnd: int | None = None
        self._area: PixelRect | None = None  # logical rect the tile is placed in
        self._free_position: FreePosition | None = None
        self._drag_offset: QPoint | None = None

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._monitor_timer = QTimer(self)
        self._monitor_timer.setInterval(MONITOR_CHECK_MS)
        self._monitor_timer.timeout.connect(self.check_monitor)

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
    def click_through(self) -> bool:
        return bool(self.windowFlags() & Qt.WindowType.WindowTransparentForInput)

    # --- settings -------------------------------------------------------------------

    def set_banner_source(self, source: Callable[[float], BenchmarkBanner | None] | None) -> None:
        """Asked on every refresh with the overlay clock. ``None`` clears the benchmark."""
        self._banner_source = source

    def apply_settings(self, settings: Settings) -> None:
        """Apply all display settings at once, including visibility. Takes effect now."""
        self._apply(settings, set_visibility=True)

    def _apply(self, settings: Settings, set_visibility: bool) -> None:
        self._settings = settings
        self._free_position = settings.free_position
        self._plan = layout_plan(settings.layout, settings.metrics)
        self._style = TileStyle(tile_metrics(settings.scale_percent))
        self._frame_state.configure(settings.graph_frames, settings.refresh_hz)
        self._timer.setInterval(round(1000 / settings.refresh_hz))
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
        """Pull the newest data; repaint if the text changed or the graph got new frames."""
        hwnd_before = self._target_hwnd
        now = self._clock()
        banner = self._banner_source(now) if self._banner_source is not None else None
        text, plan = self._with_banner(banner, self._current_text(now))
        if self._target_hwnd != hwnd_before:
            self.check_monitor()
        new_frames = self._new_frames and plan.graph
        if text == self._text and not new_frames:
            return
        self._text = text
        self._content = tile_content(text, plan)
        if self._style.height(self._content) != self.height():
            self._resize()
        self.update()

    def _with_banner(
        self, banner: BenchmarkBanner | None, live: OverlayText
    ) -> tuple[OverlayText, LayoutPlan]:
        """Live text plus the saved plan, or the temporary benchmark view.

        The saved plan (``self._plan``) is not replaced, so the next idle refresh
        draws the user's layout again.
        """
        if banner is None or banner.phase is Phase.IDLE:
            return live, self._plan
        if banner.phase is Phase.COUNTDOWN and banner.countdown is not None:
            return countdown_text(banner.countdown), COUNTDOWN_PLAN
        if banner.phase is Phase.RECORDING:
            remaining = 0.0 if banner.remaining_s is None else banner.remaining_s
            return replace(live, status=recording_status(remaining)), self._plan
        if banner.phase is Phase.SUMMARY and banner.summary is not None:
            return summary_text(banner.summary), SUMMARY_PLAN
        return live, self._plan

    def _current_text(self, now: float | None = None) -> OverlayText:
        if now is None:
            now = self._clock()
        process: str | None = None
        fps: float | None = None
        stats: FrameStats | None = None
        if self._frame_source is not None:
            status = self._frame_source.status()
            process = status.target_name
            self._target_hwnd = status.target_hwnd
            update = self._frame_state.update(status, self._frame_source.ring, now)
            fps, stats = update.fps, update.stats
            self._new_frames = update.new_frames
            self._graph_frametimes = update.graph_frametimes
            self._graph_stutters = update.graph_stutters
        return overlay_text(
            self._snapshot_source(), now=now, process=process, fps=fps, frames=stats
        )

    # --- placement ------------------------------------------------------------------

    def check_monitor(self, force: bool = False) -> None:
        """Find the area to place the tile in; re-place only if it changed (or ``force``)."""
        area = self._monitor_provider(self._target_hwnd) if self._target_hwnd else None
        screens = QGuiApplication.screens()
        infos = [screen_info(s) for s in screens]
        index = match_screen(area, infos) if area is not None else None
        if area is not None and index is not None:
            rect = placement_rect(infos[index], area.covers_monitor)
        else:
            screen = self.screen() or QGuiApplication.primaryScreen()
            rect = placement_rect(screen_info(screen), covers_monitor=False)
        if force or rect != self._area:
            self._area = rect
            self._place()

    def _place(self) -> None:
        if self._area is None or self._drag_offset is not None:
            return
        s = self._settings
        x, y = tile_position(
            self._area,
            (self.width(), self.height()),
            s.corner,
            s.offset_px,
            self._free_position,
        )
        if (x, y) != (self.x(), self.y()):
            self.move(x, y)

    def _resize(self) -> None:
        self.setFixedSize(self._style.m.width, self._style.height(self._content))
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
        self._area = rect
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

    # --- painting -------------------------------------------------------------------

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        graph = (self._graph_frametimes, self._graph_stutters, self._frame_state.graph_frames)
        self._style.paint(painter, self._content, (self.width(), self.height()), graph)
