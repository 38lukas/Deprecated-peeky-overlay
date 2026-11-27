"""Application entry point: loads settings, starts sensors, capture, overlay, tray and
hotkeys, and shuts them all down on quit (tray "Beenden" or Ctrl+C in the console)."""

from __future__ import annotations

import signal
import sys

from loguru import logger
from PySide6.QtWidgets import QApplication

from peeky.app.controller import AppController
from peeky.app.logs import setup_logging
from peeky.capture import FrameCapture
from peeky.dialogs import SettingsDialogHost, open_first_run
from peeky.hotkeys import HotkeyManager, HotkeyWindow
from peeky.overlay import OverlayWindow
from peeky.sensors import SensorThread
from peeky.settings import SettingsStore
from peeky.tray import PeekyTray


def main() -> None:
    """Start Peeky: log first, then settings, background work and the windows."""
    setup_logging()
    logger.info("Starting Peeky overlay")

    app = QApplication(sys.argv)
    app.setApplicationName("Peeky")
    # A hidden overlay or a closed dialog must not end Peeky; the tray quits it.
    app.setQuitOnLastWindowClosed(False)

    # Ctrl+C in the console quits cleanly. Python only handles the signal while Python
    # code runs; the overlay's refresh timer provides that.
    signal.signal(signal.SIGINT, lambda *_: app.quit())

    store = SettingsStore()
    settings = store.settings
    logger.info("Settings from {}", store.path)

    sensor_thread = SensorThread(interval_s=settings.sensor_interval_ms / 1000)
    sensor_thread.start()
    app.aboutToQuit.connect(sensor_thread.stop)

    frame_capture = FrameCapture(pinned_name=settings.pinned_process)
    frame_capture.start()
    app.aboutToQuit.connect(frame_capture.stop)

    overlay = OverlayWindow(
        snapshot_source=sensor_thread.snapshot, frame_source=frame_capture, settings=settings
    )
    controller = AppController(
        store, overlay, capture=frame_capture, sensors=sensor_thread, quit_app=app.quit
    )
    overlay.position_dragged.connect(controller.on_position_dragged)
    settings_dialog = SettingsDialogHost(controller)
    controller.set_settings_opener(settings_dialog.open)

    tray = PeekyTray(controller)
    tray.sync(settings)
    controller.add_listener(tray.sync)
    tray.show()
    app.aboutToQuit.connect(tray.hide)

    hotkeys = HotkeyManager(controller.hotkey_handlers())
    hotkey_window = HotkeyWindow(hotkeys.on_hotkey)
    hotkeys.start(hotkey_window.hwnd)
    app.aboutToQuit.connect(hotkeys.stop)

    if settings.overlay_visible:
        overlay.show()
        logger.info("Overlay shown at ({}, {})", overlay.x(), overlay.y())
    else:
        logger.info("Overlay hidden by settings; Ctrl+Shift+F9 or the tray shows it")
    open_first_run(controller, settings_dialog)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
