import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from peeky.capture.router import CaptureStatus
from peeky.display import MonitorArea, PixelRect
from peeky.metrics import FrameSample, RingBuffer, SensorSnapshot
from peeky.overlay import OverlayWindow
from peeky.overlay.placement import free_position_from, tile_position
from peeky.settings import Corner, FreePosition, Layout, Settings


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def test_overlay_refreshes_from_source_and_paints(app: QApplication) -> None:
    current = [SensorSnapshot()]
    overlay = OverlayWindow(snapshot_source=lambda: current[0])
    assert overlay.text.process == "Peeky"

    current[0] = SensorSnapshot(gpu_name="RTX 4070", gpu_load_percent=97.0)
    overlay.refresh()
    assert overlay.text.gpu_name == "RTX 4070"
    assert overlay.text.rows[1].value.startswith("97 %")

    image = overlay.grab()  # runs paintEvent without showing a window
    assert not image.isNull()
    assert overlay.height() > 50


def test_refresh_timer_runs_at_20_hz(app: QApplication) -> None:
    overlay = OverlayWindow()
    assert overlay._timer.interval() == 50
    assert overlay._timer.isActive()


class FakeFrames:
    def __init__(self, capacity: int = 100) -> None:
        self.ring: RingBuffer[FrameSample] = RingBuffer(capacity)
        self.state = CaptureStatus(None, None)

    def status(self) -> CaptureStatus:
        return self.state


def test_overlay_shows_process_and_fps_then_dash_after_one_second(app: QApplication) -> None:
    frames = FakeFrames()
    now = [100.0]
    overlay = OverlayWindow(frame_source=frames, clock=lambda: now[0])
    assert (overlay.text.process, overlay.text.fps) == ("Peeky", "—")

    frames.ring.extend(FrameSample(i * 0.01, 10.0) for i in range(100))
    frames.state = CaptureStatus("Game.exe", last_frame_at=100.0)
    overlay.refresh()
    assert (overlay.text.process, overlay.text.fps) == ("Game.exe", "100")

    now[0] = 101.1  # no frame for more than 1 s
    overlay.refresh()
    assert (overlay.text.process, overlay.text.fps) == ("Game.exe", "—")
    assert not overlay.grab().isNull()


def _rows(overlay: OverlayWindow) -> dict[str, str]:
    return {row.label: row.value for row in overlay.text.frame_rows}


def test_frame_rows_lows_stutters_limit(app: QApplication) -> None:
    frames = FakeFrames(capacity=10_000)
    now = [100.0]
    overlay = OverlayWindow(frame_source=frames, clock=lambda: now[0])
    assert _rows(overlay) == {"1%-Low": "—", "0,1%-Low": "—", "Stotterer": "—"}

    samples = [FrameSample(i * 0.01, 10.0, gpu_busy_ms=9.8) for i in range(200)]
    samples[150] = FrameSample(1.5, 60.0, gpu_busy_ms=9.8)  # one stutter
    frames.ring.extend(samples)
    frames.state = CaptureStatus("Game.exe", last_frame_at=100.0)
    height_before = overlay.height()
    overlay.refresh()  # new target: lows computed right away
    rows = _rows(overlay)
    assert rows["1%-Low"] == "29"  # slowest 2 of 200: 2000 / (60 + 10) ms
    assert rows["0,1%-Low"] == "—"  # fewer than 1000 frames
    assert rows["Stotterer"] == "1/min"
    assert rows["Limit"] == "GPU-Limit"
    assert "PC-Latenz" not in rows
    assert overlay.height() > height_before  # "Limit" row added
    assert not overlay.grab().isNull()

    now[0] = 101.5  # no frames for > 1 s
    overlay.refresh()
    assert _rows(overlay) == {"1%-Low": "—", "0,1%-Low": "—", "Stotterer": "—"}
    assert overlay.height() == height_before


def test_pc_latency_row_when_column_present(app: QApplication) -> None:
    frames = FakeFrames()
    frames.ring.extend(FrameSample(i * 0.01, 10.0, pc_latency_ms=21.6) for i in range(50))
    frames.state = CaptureStatus("Game.exe", last_frame_at=100.0)
    overlay = OverlayWindow(frame_source=frames, clock=lambda: 100.0)
    assert _rows(overlay)["PC-Latenz"] == "22 ms"


def test_new_frames_trigger_update_even_with_same_text(app: QApplication, monkeypatch) -> None:
    frames = FakeFrames()
    frames.ring.extend(FrameSample(i * 0.01, 10.0) for i in range(100))
    frames.state = CaptureStatus("Game.exe", last_frame_at=100.0)
    overlay = OverlayWindow(frame_source=frames, clock=lambda: 100.0)
    updates = []
    monkeypatch.setattr(overlay, "update", lambda: updates.append(1))

    overlay.refresh()  # nothing new
    assert updates == []

    frames.ring.append(FrameSample(1.0, 10.0))  # same FPS text, but a new frame
    overlay.refresh()
    assert updates == [1]

    overlay.refresh()
    assert updates == [1]


def test_graph_paints_with_frames(app: QApplication) -> None:
    frames = FakeFrames(capacity=1000)
    frames.ring.extend(FrameSample(i * 0.01, 10.0 + (i % 7) * 5) for i in range(500))
    frames.state = CaptureStatus("Game.exe", last_frame_at=100.0)
    overlay = OverlayWindow(frame_source=frames, clock=lambda: 100.0)
    assert len(overlay._graph_frametimes) == 240
    assert not overlay.grab().isNull()


# --- M4.4 / M4.5: settings, placement, click-through, dragging, monitor --------------

SCREEN = PixelRect(0, 0, 800, 800)  # the offscreen platform's only screen


def no_monitor(_hwnd: int) -> MonitorArea | None:
    raise AssertionError("no target window, Win32 must not be asked")


def test_layouts_change_height_immediately(app: QApplication) -> None:
    overlay = OverlayWindow(monitor_provider=no_monitor)
    heights = {}
    for layout in Layout:
        overlay.apply_settings(Settings(layout=layout, overlay_visible=False))
        heights[layout] = overlay.height()
        assert not overlay.grab().isNull()
    assert heights[Layout.COMPACT] < heights[Layout.STANDARD]


def test_opacity_and_scale(app: QApplication) -> None:
    overlay = OverlayWindow(monitor_provider=no_monitor)
    assert overlay.windowOpacity() == pytest.approx(0.85, abs=0.01)
    assert overlay.width() == 280
    height = overlay.height()
    overlay.apply_settings(Settings(opacity=0.5, scale_percent=200, overlay_visible=False))
    assert overlay.windowOpacity() == pytest.approx(0.5, abs=0.01)
    assert overlay.width() == 560
    assert overlay.height() > 1.5 * height
    assert not overlay.grab().isNull()


def test_visibility_from_settings(app: QApplication) -> None:
    overlay = OverlayWindow(monitor_provider=no_monitor)
    assert not overlay.isVisible()  # the caller shows it
    overlay.apply_settings(Settings())
    assert overlay.isVisible()
    overlay.apply_settings(Settings(overlay_visible=False))
    assert not overlay.isVisible()


@pytest.mark.parametrize("corner", list(Corner))
def test_corner_placement_on_screen(app: QApplication, corner: Corner) -> None:
    overlay = OverlayWindow(settings=Settings(corner=corner))
    size = (overlay.width(), overlay.height())
    assert (overlay.x(), overlay.y()) == tile_position(SCREEN, size, corner, 24)


def test_free_position_and_bottom_corner_stays_anchored_on_resize(app: QApplication) -> None:
    overlay = OverlayWindow(settings=Settings(free_position=FreePosition(x=1.0, y=0.5)))
    assert overlay.x() == 800 - overlay.width()
    overlay.apply_settings(Settings(corner=Corner.BOTTOM_LEFT, layout=Layout.COMPACT))
    assert overlay.y() + overlay.height() == 800 - 24
    overlay.hide()


def test_set_click_through_switches_flag_and_keeps_window_shown(app: QApplication) -> None:
    overlay = OverlayWindow()
    overlay.show()
    assert overlay.click_through
    overlay.set_click_through(False)
    assert not overlay.click_through
    assert not overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput
    assert overlay.isVisible()
    overlay.set_click_through(True)
    assert overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput
    assert overlay.isVisible()
    assert overlay.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    overlay.hide()


def drag(overlay: OverlayWindow, by: QPoint) -> None:
    start = QPoint(10, 10)
    QTest.mousePress(overlay, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(overlay, start + by)
    QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=start + by)


def test_drag_emits_free_position(app: QApplication) -> None:
    overlay = OverlayWindow(settings=Settings(click_through=False, layout=Layout.COMPACT))
    overlay.show()
    QTest.qWaitForWindowExposed(overlay)
    dragged: list[FreePosition] = []
    overlay.position_dragged.connect(dragged.append)
    drag(overlay, QPoint(200, 100))
    size = (overlay.width(), overlay.height())
    assert (overlay.x(), overlay.y()) == (224, 124)
    assert dragged == [free_position_from(SCREEN, size, 224, 124)]
    # The tile keeps the dragged spot when it is re-laid out.
    overlay.refresh()
    assert (overlay.x(), overlay.y()) == (224, 124)
    overlay.hide()


def test_drag_off_screen_is_clamped(app: QApplication) -> None:
    overlay = OverlayWindow(settings=Settings(click_through=False, layout=Layout.COMPACT))
    overlay.show()
    QTest.qWaitForWindowExposed(overlay)
    dragged: list[FreePosition] = []
    overlay.position_dragged.connect(dragged.append)
    drag(overlay, QPoint(-300, -300))
    assert dragged == [FreePosition(x=0.0, y=0.0)]
    assert (overlay.x(), overlay.y()) == (0, 0)
    overlay.hide()


def test_click_through_tile_does_not_drag(app: QApplication) -> None:
    overlay = OverlayWindow(settings=Settings(layout=Layout.COMPACT))
    dragged: list[FreePosition] = []
    overlay.position_dragged.connect(dragged.append)
    drag(overlay, QPoint(100, 100))
    assert dragged == []
    assert (overlay.x(), overlay.y()) == (24, 24)


def test_follows_target_monitor_and_asks_win32_only_on_change(app: QApplication) -> None:
    calls: list[int] = []
    area = MonitorArea("", PixelRect(0, 0, 800, 800), PixelRect(0, 0, 800, 760), True)

    def provider(hwnd: int) -> MonitorArea | None:
        calls.append(hwnd)
        return area

    frames = FakeFrames()
    overlay = OverlayWindow(
        frame_source=frames,
        clock=lambda: 100.0,
        settings=Settings(corner=Corner.BOTTOM_RIGHT),
        monitor_provider=provider,
    )
    assert calls == []
    frames.state = CaptureStatus("Game.exe", None, target_hwnd=0x42)
    for _ in range(20):
        overlay.refresh()
    assert calls == [0x42]  # once, on the target change
    # Fullscreen game: the whole screen, not the work area.
    assert overlay.y() + overlay.height() == 800 - 24
    overlay.check_monitor()  # the 2×/s timer
    assert calls == [0x42, 0x42]


def test_unmatched_monitor_keeps_current_screen(app: QApplication) -> None:
    frames = FakeFrames()
    frames.state = CaptureStatus("Game.exe", None, target_hwnd=0x42)
    unknown = MonitorArea("", PixelRect(5000, 0, 1920, 1080), PixelRect(5000, 0, 1920, 1080), True)
    overlay = OverlayWindow(frame_source=frames, monitor_provider=lambda h: unknown)
    assert (overlay.x(), overlay.y()) == (24, 24)


def test_level_change_repaints_when_the_string_stays(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    current = [SensorSnapshot(gpu_temp_c=79.6, timestamp=1.0)]
    overlay = OverlayWindow(
        snapshot_source=lambda: current[0],
        clock=lambda: 1.0,
        monitor_provider=no_monitor,
    )
    assert "80 °C" in overlay.text.rows[1].value
    updates: list[int] = []
    monkeypatch.setattr(overlay, "update", lambda: updates.append(1))
    overlay.refresh()
    assert updates == []
    current[0] = SensorSnapshot(gpu_temp_c=80.4, timestamp=1.0)
    overlay.refresh()
    assert "80 °C" in overlay.text.rows[1].value
    assert updates == [1]


def test_monitor_timer_runs_twice_per_second(app: QApplication) -> None:
    overlay = OverlayWindow()
    assert overlay._monitor_timer.interval() == 500
    assert overlay._monitor_timer.isActive()


def _wheel(overlay: OverlayWindow, notch: int, ctrl: bool = True) -> None:
    modifiers = Qt.KeyboardModifier.ControlModifier if ctrl else Qt.KeyboardModifier.NoModifier
    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, notch),
        Qt.MouseButton.NoButton,
        modifiers,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    overlay.wheelEvent(event)


def test_ctrl_wheel_scales_now_and_reports_after_500_ms(app: QApplication) -> None:
    overlay = OverlayWindow(settings=Settings(click_through=False), monitor_provider=no_monitor)
    width = overlay.width()
    seen: list[int] = []
    overlay.scale_changed.connect(seen.append)
    _wheel(overlay, 120)
    _wheel(overlay, 120)
    assert overlay.settings.scale_percent == 110
    assert overlay.width() > width
    assert seen == []
    assert overlay._scale_timer.isSingleShot()
    assert overlay._scale_timer.interval() == 500
    assert overlay._scale_timer.isActive()
    overlay._scale_timer.timeout.emit()
    assert seen == [110]


def test_wheel_collects_half_notches_and_needs_ctrl(app: QApplication) -> None:
    overlay = OverlayWindow(settings=Settings(click_through=False), monitor_provider=no_monitor)
    _wheel(overlay, 120, ctrl=False)
    assert overlay.settings.scale_percent == 100
    _wheel(overlay, -60)
    assert overlay.settings.scale_percent == 100
    _wheel(overlay, -60)
    assert overlay.settings.scale_percent == 95


def test_wheel_does_nothing_while_click_through(app: QApplication) -> None:
    overlay = OverlayWindow(settings=Settings(click_through=True), monitor_provider=no_monitor)
    _wheel(overlay, 120)
    assert overlay.settings.scale_percent == 100
    assert not overlay._scale_timer.isActive()


def test_tile_is_capped_to_a_narrow_screen(app: QApplication) -> None:
    overlay = OverlayWindow(monitor_provider=no_monitor)
    overlay._area = PixelRect(0, 0, 200, 800)  # a narrow monitor
    overlay._resize()
    assert overlay.width() == 200
    assert not overlay.grab().isNull()


# --- M9.1 refresh rate ------------------------------------------------------------------


def any_monitor(_hwnd: int) -> MonitorArea | None:
    """Win32 knows no monitor: the tile stays on its screen."""
    return None


def test_refresh_rate_of_the_target_monitor_moves_the_reference_line(app: QApplication) -> None:
    calls: list[int] = []
    rates = {0x42: 144, 0x43: None}

    def hz(hwnd: int) -> int | None:
        calls.append(hwnd)
        return rates[hwnd]

    frames = FakeFrames()
    overlay = OverlayWindow(
        frame_source=frames,
        clock=lambda: 100.0,
        monitor_provider=any_monitor,
        refresh_provider=hz,
    )
    assert calls == []  # no target: Win32 is not asked, Qt's screen rate is the fallback
    frames.state = CaptureStatus("Game.exe", None, target_hwnd=0x42)
    for _ in range(20):
        overlay.refresh()
    assert calls == [0x42]  # once on the target change, never per tick
    assert overlay.refresh_hz == 144
    assert overlay._style.reference_ms == pytest.approx(1000 / 144)
    overlay.check_monitor()  # the 2×/s timer
    assert calls == [0x42, 0x42]

    # Win32 knows no rate: Qt's screen rate or None, never a made-up value.
    frames.state = CaptureStatus("Game.exe", None, target_hwnd=0x43)
    overlay.refresh()
    screen = overlay.screen().refreshRate()
    assert overlay.refresh_hz == (screen if screen > 0 else None)


def test_refresh_rate_survives_new_settings_and_scale(app: QApplication) -> None:
    frames = FakeFrames()
    frames.state = CaptureStatus("Game.exe", None, target_hwnd=0x42)
    overlay = OverlayWindow(
        frame_source=frames,
        settings=Settings(click_through=False),
        monitor_provider=any_monitor,
        refresh_provider=lambda _h: 240,
    )
    overlay.refresh()
    overlay.apply_settings(Settings(layout=Layout.COMPACT))
    assert overlay._style.reference_ms == pytest.approx(1000 / 240)
    overlay.set_scale(150)
    assert overlay._style.reference_ms == pytest.approx(1000 / 240)
