import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from peeky.metrics import SensorSnapshot
from peeky.overlay import OverlayWindow


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def test_overlay_refreshes_from_source_and_paints(app: QApplication) -> None:
    current = [SensorSnapshot()]
    overlay = OverlayWindow(snapshot_source=lambda: current[0])
    assert overlay.text.title == "Peeky"

    current[0] = SensorSnapshot(gpu_name="RTX 4070", gpu_load_percent=97.0)
    overlay.refresh()
    assert overlay.text.title == "RTX 4070"
    assert overlay.text.rows[1].value.startswith("97 %")

    image = overlay.grab()  # runs paintEvent without showing a window
    assert not image.isNull()
    assert overlay.height() > 50


def test_refresh_timer_runs_at_20_hz(app: QApplication) -> None:
    overlay = OverlayWindow()
    assert overlay._timer.interval() == 50
    assert overlay._timer.isActive()
