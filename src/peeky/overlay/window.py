"""Overlay window: timer, settings, placement, dragging (M3, M4.4, M4.5).

A QTimer (``Settings.refresh_hz``, default 20 Hz) pulls the newest sensor snapshot and
frames and repaints only when the text changed, new frames arrived for a visible graph,
or the hint bubble appeared or expired. The same tick asks the optional benchmark
banner and may draw the countdown, a status line or the session summary. That layout
is temporary: the saved plan stays put. A hint bubble is extra height under the tile,
painted in the same ``paintEvent``. No second timer and no Qt signal per frame.
When the tile is not click-through, Ctrl+wheel changes the scale immediately and
``scale_changed`` fires 500 ms after the last notch. ``flash_text`` shows a short text
(the theme name after Ctrl+Shift+F6) as the status line; the same tick takes it down.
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
reference line sits at ``reference_frametime_ms(hz)``, and the FPS colour "relativ zur
Bildwiederholrate" uses the same Hz.

Display (M9.3, M9.4): ``DisplayWatch`` reads the ring at most once per second for VSync
and the present mode; the hint sample carries both flags and ``presentmon_lost``.
``display_status`` gives the display check (M9.5) the current picture.

Painting (M8.9): ``RenderCache`` keeps the static layer of the tile as a pixmap; a
new area or another screen drops it. ``PaintTimer`` measures every ``paintEvent``
with ``time.perf_counter`` and logs mean and maximum every 10 s at debug level.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from typing import Protocol

from loguru import logger
from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QMouseEvent, QPainter, QPaintEvent, QScreen, QWheelEvent
from PySide6.QtWidgets import QWidget

from peeky.capture.router import CaptureStatus
from peeky.display import (
    DEFAULT_REFRESH_HZ,
    MonitorArea,
    PixelRect,
    ScreenInfo,
    match_screen,
    placement_rect,
    reference_frametime_ms,
)
from peeky.display.monitor import monitor_area
from peeky.display.refresh import refresh_rate_hz
from peeky.metrics import DisplayStatus, DisplayWatch, FrameSample, RingBuffer, SensorSnapshot
from peeky.notify import HintSample, HintSession
from peeky.overlay.bubble import extra_height, paint_bubble
from peeky.overlay.coloring import apply_levels
from peeky.overlay.frame_state import FrameState
from peeky.overlay.layouts import (
    COUNTDOWN_PLAN,
    SUMMARY_PLAN,
    LayoutPlan,
    TileContent,
    layout_plan,
    stepped_scale,
    tile_content,
    tile_metrics,
)
from peeky.overlay.placement import free_position_from, tile_position
from peeky.overlay.render_cache import PaintTimer, RenderCache
from peeky.overlay.style import resolve_style
from peeky.overlay.text import (
    FrameStats,
    OverlayText,
    countdown_text,
    is_stale,
    overlay_text,
    recording_status,
    summary_text,
)
from peeky.overlay.thresholds import Level
from peeky.overlay.tile import TileStyle
from peeky.recording.benchmark import BenchmarkBanner, Phase
from peeky.settings import FreePosition, Settings

MONITOR_CHECK_MS = 500
SCALE_SAVE_DELAY_MS = 500
_WHEEL_NOTCH = 120  # angleDelta units per wheel notch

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
        banner_source: Callable[[float], BenchmarkBanner | None] | None = None,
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
        self._monitor_name: str | None = None
        self._display = DisplayWatch()
        self._presentmon_lost = False
        self._banner_source = banner_source
        self._settings = settings or Settings()
        # Frame state, touched only by the UI timer.
        self._frame_state = FrameState(self._settings.graph_frames, self._settings.refresh_hz)
        self._graph_frametimes: tuple[float, ...] = ()
        self._graph_stutters: tuple[bool, ...] = ()
        self._new_frames = False
        self._target_hwnd: int | None = None
        self._on_window: Callable[[int | None], None] | None = None
        self._area: PixelRect | None = None  # logical rect the tile is placed in
        self._free_position: FreePosition | None = None
        self._drag_offset: QPoint | None = None
        self._on_target: Callable[[str | None], None] | None = None
        self._target_name: str | None = None
        self._hints = HintSession()
        self._bubble_text: str | None = None
        self._hint_sample = HintSample()
        self._levels: dict[str, Level] = {}
        self._flash: str | None = None
        self._flash_until = 0.0
        self._render_cache = RenderCache()
        self._paint_timer = paint_timer or PaintTimer()
        self._screen_name: str | None = None

        self._timer = QTimer(self)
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
    def display_status(self) -> DisplayStatus:
        """Target, monitor, Hz, FPS, VSync and fullscreen guess for the display check."""
        sample = self._hint_sample
        return DisplayStatus(
            target=sample.target,
            hwnd=self._target_hwnd,
            monitor=self._monitor_name,
            refresh_hz=self._refresh_hz,
            fps=sample.live_fps,
            vsync=self._display.vsync,
            present_mode=self._display.present_mode,
            exclusive=self._display.exclusive,
            presentmon_lost=self._presentmon_lost,
        )

    @property
    def click_through(self) -> bool:
        return bool(self.windowFlags() & Qt.WindowType.WindowTransparentForInput)

    # --- settings -------------------------------------------------------------------

    @property
    def bubble_text(self) -> str | None:
        return self._bubble_text

    def set_banner_source(self, source: Callable[[float], BenchmarkBanner | None] | None) -> None:
        """Asked on every refresh with the overlay clock. ``None`` clears the benchmark."""
        self._banner_source = source

    @property
    def flash(self) -> str | None:
        """The short text on the tile right now, or ``None``."""
        return self._flash

    def flash_text(self, text: str, seconds: float = 1.5) -> None:
        """Show ``text`` small in the tile for ``seconds``, then the normal tile again.

        It takes the status line unless a recording already uses it. No timer of its
        own: the refresh tick compares the overlay clock with the end time.
        """
        self._flash = text
        self._flash_until = self._clock() + seconds
        self.refresh()

    def set_on_target(self, callback: Callable[[str | None], None] | None) -> None:
        """Called from ``refresh`` when ``CaptureStatus.target_name`` changes. Not a signal."""
        self._on_target = callback

    def set_on_window(self, callback: Callable[[int | None], None] | None) -> None:
        """Called from ``refresh`` when the target's window handle changes (M9.2)."""
        self._on_window = callback

    def apply_settings(self, settings: Settings) -> None:
        """Apply all display settings at once, including visibility. Takes effect now."""
        self._apply(settings, set_visibility=True)

    def _apply(self, settings: Settings, set_visibility: bool) -> None:
        self._settings = settings
        self._free_position = settings.free_position
        self._levels = {}
        self._plan = layout_plan(settings.layout, settings.metrics, settings.style.metric_order)
        self._style = TileStyle(
            tile_metrics(settings.scale_percent),
            resolve_style(settings.style, settings.scale_percent),
        )
        self._style.reference_ms = reference_frametime_ms(self._refresh_hz)
        self._frame_state.configure(settings.graph_frames, settings.refresh_hz)
        self._timer.setInterval(round(1000 / settings.refresh_hz))
        self.setWindowOpacity(settings.opacity)
        now = self._clock()
        self._text = self._with_flash(self._current_text(now), now)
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
        """Pull the newest data; repaint if text, graph, levels or the bubble changed.

        An expired bubble is taken down on this tick even when the tile text and the
        graph did not change. That check happens before the early return. A colour
        level lives on the text, so a level change repaints when the strings did not.
        """
        hwnd_before = self._target_hwnd
        now = self._clock()
        self._notify_target()
        banner = self._banner_source(now) if self._banner_source is not None else None
        text, plan = self._with_banner(banner, self._current_text(now))
        text = self._with_flash(text, now)
        if self._target_hwnd != hwnd_before:
            self.check_monitor()
            if self._on_window is not None:
                self._on_window(self._target_hwnd)
        view = self._hints.update(now, self._hint_sample, self._settings)
        self._bubble_text = view.text or None
        new_frames = self._new_frames and plan.graph
        if text == self._text and not new_frames and not view.changed:
            return
        self._text = text
        self._content = tile_content(text, plan)
        if (self._tile_width(), self._window_height()) != (self.width(), self.height()):
            self._resize()
        self.update()

    def _with_flash(self, text: OverlayText, now: float) -> OverlayText:
        """``text`` with the flash text as status line while it lasts."""
        if self._flash is not None and now >= self._flash_until:
            self._flash = None
        if self._flash is None or text.status is not None:
            return text
        return replace(text, status=self._flash)

    def _notify_target(self) -> None:
        name = None if self._frame_source is None else self._frame_source.status().target_name
        if name == self._target_name:
            return
        self._target_name = name
        if self._on_target is not None:
            self._on_target(name)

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
            style = self._settings.style
            return summary_text(
                banner.summary, label_style=style.label_style, show_units=style.show_units
            ), SUMMARY_PLAN
        return live, self._plan

    def _current_text(self, now: float | None = None) -> OverlayText:
        if now is None:
            now = self._clock()
        process: str | None = None
        fps: float | None = None
        stats: FrameStats | None = None
        minute_fps: float | None = None
        snapshot = self._snapshot_source()
        source = self._frame_source
        if source is not None:
            status = source.status()
            process = status.target_name
            self._target_hwnd = status.target_hwnd
            self._presentmon_lost = status.presentmon_lost
            update = self._frame_state.update(status, source.ring, now)
            fps, stats = update.fps, update.stats
            minute_fps = update.minute_fps
            self._new_frames = update.new_frames
            self._graph_frametimes = update.graph_frametimes
            self._graph_stutters = update.graph_stutters
            # At most once per second; a skipped tick does not copy the ring.
            flipped = self._display.update(now, process, source.ring.latest, self._refresh_hz)
            if flipped is not None:
                _log_fullscreen_guess(process, flipped, self._display.present_mode)
        # VSync and fullscreen only count while the game presents (live FPS shown).
        presenting = fps is not None
        vsync = self._display.vsync
        # A sensor reading older than 3 s is missing for hints. The tile does the same.
        stale = is_stale(snapshot, now)
        low = None if stats is None else stats.one_percent_low
        self._hint_sample = HintSample(
            target=process,
            live_fps=fps,
            one_percent_low=low,
            minute_fps=minute_fps,
            gpu_temp_c=None if stale else snapshot.gpu_temp_c,
            cpu_temp_c=None if stale else snapshot.cpu_temp_c,
            gpu_load_percent=None if stale else snapshot.gpu_load_percent,
            gpu_clock_mhz=None if stale else snapshot.gpu_clock_mhz,
            vsync=presenting and vsync is not None and vsync.on,
            exclusive_fullscreen=presenting and self._display.exclusive is True,
            presentmon_lost=self._presentmon_lost,
        )
        look = self._settings.style
        text = overlay_text(
            snapshot,
            now=now,
            process=process,
            fps=fps,
            frames=stats,
            label_style=look.label_style,
            show_units=look.show_units,
        )
        stutters = None if stats is None else stats.stutters_per_minute
        text, self._levels = apply_levels(
            text,
            fps=fps,
            low=low,
            stutters_per_minute=None if stutters is None else float(stutters),
            gpu_temp_c=None if stale else snapshot.gpu_temp_c,
            cpu_temp_c=None if stale else snapshot.cpu_temp_c,
            style=look,
            gpu_bad_c=self._settings.gpu_temp_limit_c,
            cpu_bad_c=self._settings.cpu_temp_limit_c,
            previous=self._levels,
            refresh_hz=self._refresh_hz or DEFAULT_REFRESH_HZ,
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
        name = area.device if area is not None else ""
        if not name and shown_on is not None:
            name = shown_on.name()
        self._monitor_name = name or None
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
        """New Hz: move the graph's reference line and recolour on the next tick."""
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
            s.offset_px,
            self._free_position,
        )
        if (x, y) != (self.x(), self.y()):
            self.move(x, y)

    def _tile_width(self) -> int:
        """``width_for`` the shown content, never wider than the screen area."""
        max_width = self._area.w if self._area is not None else None
        return self._style.width_for(self._content, max_width=max_width)

    def _window_height(self) -> int:
        return self._style.height(self._content) + extra_height(self._style, self._bubble_text)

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
            self._style = TileStyle(
                tile_metrics(scale_percent), resolve_style(settings.style, scale_percent)
            )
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
            graph = (self._graph_frametimes, self._graph_stutters, self._frame_state.graph_frames)
            # The tile keeps its measured size. The bubble is extra height under it, so
            # ``paint`` must not see the grown window or it would stretch the tile.
            tile = (self._tile_width(), self._style.height(self._content))
            self._render_cache.paint(painter, self._style, self._content, tile, graph)
            if self._bubble_text:
                paint_bubble(painter, self._style, self._bubble_text, tile[1], tile[0])
        finally:
            painter.end()
        self._paint_timer.stop(started)


def _screen_hz(screen: QScreen | None) -> float | None:
    """Qt's refresh rate of ``screen``; ``None`` when Qt reports nothing usable."""
    if screen is None:
        return None
    hz = screen.refreshRate()
    return hz if hz > 0 else None


def _log_fullscreen_guess(target: str | None, exclusive: bool, mode: str | None) -> None:
    """M9.4: the heuristic is noted in the log each time its guess changes."""
    if exclusive:
        logger.info(
            "{}: likely exclusive fullscreen (present mode {}); overlay not visible", target, mode
        )
    else:
        logger.info("{}: not exclusive fullscreen (present mode {})", target, mode)
