import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from peeky.capture.router import CaptureStatus
from peeky.metrics import FrameSample, RingBuffer, SensorSnapshot
from peeky.overlay import OverlayWindow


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
    def __init__(self) -> None:
        self.ring: RingBuffer[FrameSample] = RingBuffer(100)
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
