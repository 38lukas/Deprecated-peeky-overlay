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
