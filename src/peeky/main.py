"""Application entry point."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from loguru import logger
from PySide6.QtWidgets import QApplication

from peeky.overlay import OverlayWindow
from peeky.sensors import SensorThread


def app_data_dir() -> Path:
    """Return ``%APPDATA%\\Peeky``, creating it if needed."""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise RuntimeError("APPDATA is not set; Peeky requires Windows.")
    path = Path(appdata) / "Peeky"
    path.mkdir(parents=True, exist_ok=True)
    return path


def setup_logging() -> Path:
    """Configure loguru: daily file under ``%APPDATA%\\Peeky\\logs``, keep 7 files."""
    log_dir = app_data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "peeky.log"

    logger.remove()
    logger.add(sys.stderr, level="INFO")
    logger.add(
        log_file,
        rotation="00:00",
        retention=7,
        encoding="utf-8",
        level="DEBUG",
    )
    logger.info("Logging to {}", log_file)
    return log_file


def main() -> None:
    """Start Peeky: log first, then the overlay window."""
    setup_logging()
    logger.info("Starting Peeky overlay")

    app = QApplication(sys.argv)
    app.setApplicationName("Peeky")
    app.setQuitOnLastWindowClosed(True)

    sensor_thread = SensorThread()
    sensor_thread.start()
    app.aboutToQuit.connect(sensor_thread.stop)

    overlay = OverlayWindow()
    overlay.show()
    logger.info("Overlay shown at ({}, {})", overlay.x(), overlay.y())

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
