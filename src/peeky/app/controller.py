"""The one place that changes settings at runtime (M4.2, M4.3, M4.6, M5.2, M5.4, M5.5).

Hotkeys, tray menu, overlay drags and the settings dialog only call ``AppController``.
It saves every change through the ``SettingsStore``, applies it to the overlay, the frame
capture and the sensor thread, and tells listeners (the tray's check marks) about it.
The record hotkey starts and stops a session. The benchmark hotkey runs a countdown,
a recording of ``benchmark_seconds`` and a summary; the overlay calls ``overlay_banner``
on each refresh. ``open_sessions`` opens the evaluation dialog. No Qt import: tests use
fakes for every part. Main thread only.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from loguru import logger

from peeky.hotkeys.keys import HotkeyAction
from peeky.recording import BenchmarkBanner, BenchmarkDriver, SessionKind
from peeky.settings import FreePosition, Settings

SettingsListener = Callable[[Settings], None]


class _Store(Protocol):
    @property
    def settings(self) -> Settings: ...
    def update(self, **changes: Any) -> Settings: ...


class _Overlay(Protocol):
    def apply_settings(self, settings: Settings) -> None: ...
    def set_click_through(self, enabled: bool) -> None: ...
    def setVisible(self, visible: bool) -> None: ...


class _CaptureStatus(Protocol):
    target_name: str | None


class _Capture(Protocol):
    def set_pinned_name(self, name: str | None) -> None: ...
    def status(self) -> _CaptureStatus: ...


class _Sensors(Protocol):
    def set_interval_s(self, interval_s: float) -> None: ...


class _Recorder(Protocol):
    @property
    def active(self) -> bool: ...
    def start_recording(self, process_name: str, kind: SessionKind) -> int: ...
    def stop_recording(self) -> object: ...


class _Sessions(Protocol):
    """What the benchmark needs from ``SessionDatabase``. Tests pass a fake."""

    def frames(self, session_id: int) -> Sequence[object]: ...
    def sensors(self, session_id: int) -> Sequence[object]: ...


class AppController:
    def __init__(
        self,
        store: _Store,
        overlay: _Overlay,
        capture: _Capture | None = None,
        sensors: _Sensors | None = None,
        quit_app: Callable[[], None] | None = None,
        recorder: _Recorder | None = None,
        sessions: _Sessions | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._store = store
        self._overlay = overlay
        self._capture = capture
        self._sensors = sensors
        self._quit_app = quit_app
        self._recorder = recorder
        self._clock = clock
        self._benchmark = None if recorder is None else BenchmarkDriver(recorder, sessions)
        self._listeners: list[SettingsListener] = []
        self._settings_opener: Callable[[], None] | None = None
        self._sessions_opener: Callable[[], None] | None = None

    @property
    def settings(self) -> Settings:
        return self._store.settings

    def add_listener(self, listener: SettingsListener) -> None:
        """Call ``listener(settings)`` after every change."""
        self._listeners.append(listener)

    def set_settings_opener(self, opener: Callable[[], None] | None) -> None:
        """What ``open_settings`` runs: the settings dialog (M4.6)."""
        self._settings_opener = opener

    def set_sessions_opener(self, opener: Callable[[], None] | None) -> None:
        """What ``open_sessions`` runs: the sessions dialog (M5.5)."""
        self._sessions_opener = opener

    def hotkey_handlers(self) -> dict[HotkeyAction, Callable[[], None]]:
        return {
            HotkeyAction.TOGGLE_OVERLAY: self.toggle_overlay,
            HotkeyAction.TOGGLE_CLICK_THROUGH: self.toggle_click_through,
            HotkeyAction.OPEN_SETTINGS: self.open_settings,
            HotkeyAction.RECORD: self.toggle_recording,
            HotkeyAction.BENCHMARK: self.start_benchmark,
        }

    # --- actions --------------------------------------------------------------------

    def toggle_overlay(self) -> None:
        settings = self._store.update(overlay_visible=not self.settings.overlay_visible)
        self._overlay.setVisible(settings.overlay_visible)
        logger.info("Overlay {}", "shown" if settings.overlay_visible else "hidden")
        self._notify(settings)

    def toggle_click_through(self) -> None:
        """Off = the tile can be dragged with the mouse; on = clicks reach the game."""
        settings = self._store.update(click_through=not self.settings.click_through)
        self._overlay.set_click_through(settings.click_through)
        logger.info("Click-through {}", "on" if settings.click_through else "off (draggable)")
        self._notify(settings)

    def on_position_dragged(self, position: FreePosition) -> None:
        """Save where the tile was dragged to; the overlay already shows it there."""
        settings = self._store.update(free_position=position)
        logger.info("Overlay dragged to free position ({:.3f}, {:.3f})", position.x, position.y)
        self._notify(settings)

    def open_settings(self) -> None:
        if self._settings_opener is None:
            logger.info("Einstellungsdialog folgt (M4.6)")
            return
        self._settings_opener()

    def open_sessions(self) -> None:
        if self._sessions_opener is None:
            logger.info("Sessiondialog folgt (M5.5)")
            return
        self._sessions_opener()

    def toggle_recording(self) -> None:
        """Start a recording of the current target, or stop the one that is running."""
        if self._benchmark is not None and self._benchmark.running:
            logger.info("Recording hotkey ignored: a benchmark is running")
            return
        recorder = self._recorder
        if recorder is None:
            logger.info("No session recorder; recording hotkey ignored")
            return
        if recorder.active:
            recorder.stop_recording()
            logger.info("Recording stopped")
            return
        name = self._recording_name()
        session_id = recorder.start_recording(name, SessionKind.RECORDING)
        logger.info("Recording started for {} (session {})", name, session_id)

    def start_benchmark(self) -> None:
        """Start a benchmark, cancel the one on screen, or dismiss its summary.

        A manual recording that is already running is left alone. When a new run
        starts and the overlay is hidden, it is shown the same way as the overlay hotkey.
        """
        driver = self._benchmark
        if driver is None:
            logger.info("No session recorder; benchmark hotkey ignored")
            return
        result = driver.press(
            self._clock(), self.settings.benchmark_seconds, self._recording_name()
        )
        if result == "started" and not self.settings.overlay_visible:
            self.toggle_overlay()

    def overlay_banner(self, now: float) -> BenchmarkBanner | None:
        """Advance the benchmark to ``now`` (the overlay's clock). ``None`` when idle."""
        driver = self._benchmark
        if driver is None:
            return None
        return driver.tick(now)

    def _recording_name(self) -> str:
        capture = self._capture
        if capture is None:
            return "Peeky"
        name = capture.status().target_name
        if name is None:
            return "Peeky"
        return name

    def apply(self, settings: Settings) -> None:
        """Save ``settings`` and apply them everywhere at once (used by the dialog)."""
        old = self.settings
        changes = {
            name: getattr(settings, name)
            for name in Settings.model_fields
            if getattr(settings, name) != getattr(old, name)
        }
        if not changes:
            return
        new = self._store.update(**changes)
        self._overlay.apply_settings(new)
        if "pinned_process" in changes and self._capture is not None:
            self._capture.set_pinned_name(new.pinned_process)
        if "sensor_interval_ms" in changes and self._sensors is not None:
            self._sensors.set_interval_s(new.sensor_interval_ms / 1000)
        logger.info("Settings changed: {}", ", ".join(sorted(changes)))
        self._notify(new)

    def quit(self) -> None:
        """End Peeky; the app's ``aboutToQuit`` stops sensors, PresentMon and hotkeys."""
        logger.info("Quit requested")
        if self._quit_app is not None:
            self._quit_app()

    def _notify(self, settings: Settings) -> None:
        for listener in self._listeners:
            listener(settings)
