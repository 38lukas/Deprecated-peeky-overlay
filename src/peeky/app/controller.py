"""The one place that changes settings at runtime (M4.2, M4.3, M4.6).

Hotkeys, tray menu, overlay drags and the settings dialog only call ``AppController``.
It saves every change through the ``SettingsStore``, applies it to the overlay, the frame
capture and the sensor thread, and tells listeners (the tray's check marks) about it.
No Qt import: tests use fakes for every part. Main thread only.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from loguru import logger

from peeky.hotkeys.keys import HotkeyAction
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


class _Capture(Protocol):
    def set_pinned_name(self, name: str | None) -> None: ...


class _Sensors(Protocol):
    def set_interval_s(self, interval_s: float) -> None: ...


class AppController:
    def __init__(
        self,
        store: _Store,
        overlay: _Overlay,
        capture: _Capture | None = None,
        sensors: _Sensors | None = None,
        quit_app: Callable[[], None] | None = None,
    ) -> None:
        self._store = store
        self._overlay = overlay
        self._capture = capture
        self._sensors = sensors
        self._quit_app = quit_app
        self._listeners: list[SettingsListener] = []
        self._settings_opener: Callable[[], None] | None = None

    @property
    def settings(self) -> Settings:
        return self._store.settings

    def add_listener(self, listener: SettingsListener) -> None:
        """Call ``listener(settings)`` after every change."""
        self._listeners.append(listener)

    def set_settings_opener(self, opener: Callable[[], None] | None) -> None:
        """What ``open_settings`` runs: the settings dialog (M4.6)."""
        self._settings_opener = opener

    def hotkey_handlers(self) -> dict[HotkeyAction, Callable[[], None]]:
        return {
            HotkeyAction.TOGGLE_OVERLAY: self.toggle_overlay,
            HotkeyAction.TOGGLE_CLICK_THROUGH: self.toggle_click_through,
            HotkeyAction.OPEN_SETTINGS: self.open_settings,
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
