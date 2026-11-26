"""Application entry point: starts logging, sensors and the overlay, shuts them down."""

from __future__ import annotations

import signal
import sys

from loguru import logger
from PySide6.QtWidgets import QApplication

from peeky.app.logs import setup_logging
from peeky.capture import FrameCapture
from peeky.overlay import OverlayWindow
from peeky.sensors import SensorThread


def main() -> None:
    """Start Peeky: log first, then the overlay window."""
    setup_logging()
    logger.info("Starting Peeky overlay")

    app = QApplication(sys.argv)
    app.setApplicationName("Peeky")
    app.setQuitOnLastWindowClosed(True)

    # Ctrl+C in the console quits cleanly (until the tray menu exists in M4). Python only
    # handles the signal while Python code runs; the overlay's 20 Hz timer provides that.
    signal.signal(signal.SIGINT, lambda *_: app.quit())

    sensor_thread = SensorThread()
    sensor_thread.start()
    app.aboutToQuit.connect(sensor_thread.stop)

    # Pinned process name comes from the settings once they exist (M4).
    frame_capture = FrameCapture()
    frame_capture.start()
    app.aboutToQuit.connect(frame_capture.stop)

    overlay = OverlayWindow(snapshot_source=sensor_thread.snapshot, frame_source=frame_capture)
    overlay.show()
    logger.info("Overlay shown at ({}, {})", overlay.x(), overlay.y())

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
