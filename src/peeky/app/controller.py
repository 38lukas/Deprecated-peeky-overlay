"""The one place that changes settings at runtime (M4.2, M4.3, M4.6, M5, M7).

Hotkeys, tray menu, overlay drags and the settings dialog only call ``AppController``.
It saves every change through the ``SettingsStore``, applies it to the overlay, the frame
capture and the sensor thread, and tells listeners (the tray's check marks) about it.
The record hotkey starts and stops a session. The benchmark hotkey runs a countdown,
a recording of ``benchmark_seconds`` and a summary; the overlay calls ``overlay_banner``
on each refresh. A target change (``on_target``) lays a game profile over the overlay
without writing the global settings. Autostart runs only when that switch changes.
``preview`` shows settings on the overlay without saving; cancel puts the stored
settings back, including ``_effective``. No Qt import: tests use fakes for every
part. Main thread only.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from loguru import logger

from peeky.app.autostart import (
    CREATE_FAILED,
    DELETE_FAILED,
    NEEDS_BUILT_EXE,
    AutostartResult,
    CommandResult,
    disable_autostart,
    enable_autostart,
    subprocess_runner,
)
from peeky.hotkeys.keys import HotkeyAction
from peeky.recording import BenchmarkBanner, BenchmarkDriver, SessionKind
from peeky.settings import FreePosition, Settings, for_overlay, with_profile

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
        executable: str | None = None,
        task_runner: Callable[[list[str]], CommandResult] | None = None,
    ) -> None:
        self._store = store
        self._overlay = overlay
        self._capture = capture
        self._sensors = sensors
        self._quit_app = quit_app
        self._recorder = recorder
        self._clock = clock
        self._executable = sys.executable if executable is None else executable
        self._task_runner = subprocess_runner if task_runner is None else task_runner
        self._benchmark = None if recorder is None else BenchmarkDriver(recorder, sessions)
        self._listeners: list[SettingsListener] = []
        self._settings_opener: Callable[[], None] | None = None
        self._sessions_opener: Callable[[], None] | None = None
        # Last settings handed to the overlay, including a profile laid on top.
        self._effective = store.settings
        self._target_name: str | None = None

    @property
    def settings(self) -> Settings:
        return self._store.settings

    @property
    def effective(self) -> Settings:
        """What the overlay shows: the store plus a game profile or a dialog preview."""
        return self._effective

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

    def on_target(self, name: str | None) -> None:
        """The overlay saw a new target name. Lay that game's profile over the tile.

        The store keeps the global settings. The overlay receives a copy whose layout,
        corner and hint switches come from the profile, or the store settings when the
        name has none. A profile also clears the dragged position on that copy only.
        """
        self._target_name = name
        effective = for_overlay(self._store.settings, name)
        self._effective = effective
        self._overlay.apply_settings(effective)

    def save_profile(self) -> None:
        """Store the effective layout, corner and hint switches under the current target.

        With no target nothing is written and one line is logged. The menu item stays.
        """
        name = self._target_name
        if name is None:
            logger.info("No target process; profile not saved")
            return
        updated = with_profile(self._store.settings, name, self._effective)
        self._store.update(profiles=updated.profiles)
        logger.info("Saved profile for {}", name)

    def apply(self, settings: Settings) -> str | None:
        """Save ``settings`` and put them on the overlay (used by the dialog).

        Returns a German message when autostart could not be changed. ``autostart``
        is then left as it was; every other edited field is still saved. The profile
        is not laid back over the overlay until the next target change.
        """
        settings, message = self._apply_autostart(settings)
        old = self.settings
        changes = {
            name: getattr(settings, name)
            for name in Settings.model_fields
            if getattr(settings, name) != getattr(old, name)
        }
        if not changes:
            return message
        new = self._store.update(**changes)
        self._effective = new
        self._overlay.apply_settings(new)
        if "pinned_process" in changes and self._capture is not None:
            self._capture.set_pinned_name(new.pinned_process)
        if "sensor_interval_ms" in changes and self._sensors is not None:
            self._sensors.set_interval_s(new.sensor_interval_ms / 1000)
        logger.info("Settings changed: {}", ", ".join(sorted(changes)))
        self._notify(new)
        return message

    def preview(self, settings: Settings) -> None:
        """Show ``settings`` on the overlay without saving.

        The store, the file and autostart stay as they are. Listeners are not
        told. ``_effective`` becomes ``settings``, so a profile saved during the
        preview copies that state. Cancel calls ``preview`` with the saved look on
        top of ``effective``, so a profile and a wheel scale stay.
        """
        self._effective = settings
        self._overlay.apply_settings(settings)

    def on_scale_changed(self, scale_percent: int) -> None:
        """Save a scale the tile already shows. Does not call ``apply_settings`` again.

        The overlay window applied the scale on the wheel notch and emits this
        500 ms later. Autostart is not touched. ``_effective`` keeps a profile or
        a preview and only the scale is replaced.
        """
        if (
            scale_percent == self.settings.scale_percent
            and scale_percent == self._effective.scale_percent
        ):
            return
        new = self._store.update(scale_percent=scale_percent)
        self._effective = self._effective.model_copy(update={"scale_percent": scale_percent})
        logger.info("Overlay scale {} %", scale_percent)
        self._notify(new)

    def _apply_autostart(self, settings: Settings) -> tuple[Settings, str | None]:
        """Create or delete the logon task when the switch changed. Never at startup."""
        if settings.autostart == self.settings.autostart:
            return settings, None
        if settings.autostart:
            outcome = enable_autostart(self._executable, self._task_runner)
            if outcome is AutostartResult.OK:
                return settings, None
            kept = settings.model_copy(update={"autostart": False})
            if outcome is AutostartResult.NEEDS_EXE:
                return kept, NEEDS_BUILT_EXE
            return kept, CREATE_FAILED
        outcome = disable_autostart(self._task_runner)
        if outcome is AutostartResult.OK:
            return settings, None
        return settings.model_copy(update={"autostart": True}), DELETE_FAILED

    def quit(self) -> None:
        """End Peeky; the app's ``aboutToQuit`` stops sensors, PresentMon and hotkeys."""
        logger.info("Quit requested")
        if self._quit_app is not None:
            self._quit_app()

    def _notify(self, settings: Settings) -> None:
        for listener in self._listeners:
            listener(settings)
