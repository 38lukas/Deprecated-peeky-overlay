"""Application entry point: loads settings, starts sensors, capture, recording, overlay,
tray and hotkeys, and shuts them all down on quit (tray "Beenden" or Ctrl+C in the console)."""

from __future__ import annotations

import signal
import sys

from loguru import logger
from PySide6.QtWidgets import QApplication

from peeky.app.controller import AppController
from peeky.app.logs import setup_logging
from peeky.capture import FrameCapture
from peeky.dialogs import (
    DisplayCheckHost,
    SessionsDialogHost,
    SettingsDialogHost,
    open_first_run,
)
from peeky.hotkeys import HotkeyManager, HotkeyWindow
from peeky.overlay import OverlayWindow
from peeky.recording import SessionDatabase, SessionRecorder, sessions_db_path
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

    database = SessionDatabase(sessions_db_path())
    recorder = SessionRecorder(database, sensor_thread.snapshot)
    recorder.start()

    frame_capture = FrameCapture(pinned_name=settings.pinned_process, frame_sink=recorder)
    frame_capture.start()
    # Stop the reader before the final flush, so nothing is offered while it runs.
    app.aboutToQuit.connect(frame_capture.stop)
    app.aboutToQuit.connect(recorder.shutdown)

    overlay = OverlayWindow(
        snapshot_source=sensor_thread.snapshot, frame_source=frame_capture, settings=settings
    )
    controller = AppController(
        store,
        overlay,
        capture=frame_capture,
        sensors=sensor_thread,
        quit_app=app.quit,
        recorder=recorder,
        sessions=database,
    )
    # The overlay exists first; the benchmark banner is wired once the controller does.
    overlay.set_banner_source(controller.overlay_banner)
    overlay.set_on_target(controller.on_target)
    overlay.set_on_window(controller.on_target_window)
    controller.set_display_source(lambda: overlay.display_status)
    # A window Peeky made borderless gets its frame back when Peeky ends (M9.2).
    app.aboutToQuit.connect(controller.restore_all)
    overlay.position_dragged.connect(controller.on_position_dragged)
    overlay.scale_changed.connect(controller.on_scale_changed)
    settings_dialog = SettingsDialogHost(controller)
    controller.set_settings_opener(settings_dialog.open)
    sessions_dialog = SessionsDialogHost(database)
    controller.set_sessions_opener(sessions_dialog.open)
    display_check = DisplayCheckHost(controller)
    controller.set_display_check_opener(display_check.open)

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
