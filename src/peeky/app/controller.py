"""The one place that changes settings at runtime (M4.2, M4.3, M4.6, M5, M7).

Hotkeys, tray menu, overlay drags and the settings dialog only call ``AppController``.
It saves every change through the ``SettingsStore``, applies it to the overlay, the frame
capture and the sensor thread, and tells listeners (the tray's check marks) about it.
The record hotkey starts and stops a session. The benchmark hotkey runs a countdown,
a recording of ``benchmark_seconds`` and a summary; the overlay calls ``overlay_banner``
on each refresh. A target change (``on_target``) lays a game profile over the overlay
without writing the global settings, including a profile theme (M8.8). Ctrl+Shift+F6
(``next_theme``) saves the next favorite theme and flashes its name on the tile (M8.6).
Autostart runs only when that switch changes.
``make_borderless`` / ``restore_window`` change the target's window style (M9.2), only
because the user asked for it in the display check or with "Randlos automatisch" in the
game's profile (M7.3). One ``BorderlessWindow`` per window handle remembers the original.
A target change or the game ending does not restore anything: the window stays as the
user chose, and a window that is gone has nothing to restore. When Peeky ends,
``restore_all`` puts every still-changed window back, so no game is left without the
"Zurücksetzen" button that changed it.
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
from peeky.metrics import DisplayStatus
from peeky.recording import BenchmarkBanner, BenchmarkDriver, SessionKind
from peeky.settings import (
    FreePosition,
    OverlayStyle,
    Settings,
    find_profile,
    find_theme,
    for_overlay,
    list_user_themes,
    missing_profile_theme,
    next_favorite,
    theme_names,
    themes_dir,
    with_borderless_auto,
    with_profile,
)

SettingsListener = Callable[[Settings], None]
UserThemesSource = Callable[[], Sequence[tuple[str, OverlayStyle]]]
THEME_FLASH_S = 1.5

# German results of the borderless buttons (M9.2), shown in the display check.
BORDERLESS_DONE = "Fenster ist jetzt randlos."
BORDERLESS_ALREADY = "Fenster ist schon randlos."
BORDERLESS_NO_WINDOW = "Kein Spielfenster erkannt."
BORDERLESS_EXCLUSIVE = (
    "Exklusives Vollbild lässt sich von außen nicht umstellen. Im Spiel „Randloses Fenster“ wählen."
)
BORDERLESS_NOT_WINDOWED = "Kein Fenstermodus – Peeky ändert nur Fenster mit Rahmen."
BORDERLESS_FAILED = "Windows hat die Änderung abgelehnt."
RESTORE_DONE = "Fenster zurückgesetzt."
RESTORE_NOTHING = "Nichts zurückzusetzen."


def _disk_user_themes() -> Sequence[tuple[str, OverlayStyle]]:
    return list_user_themes(themes_dir())


class _Store(Protocol):
    @property
    def settings(self) -> Settings: ...
    def update(self, **changes: Any) -> Settings: ...


class _Overlay(Protocol):
    def apply_settings(self, settings: Settings) -> None: ...
    def set_click_through(self, enabled: bool) -> None: ...
    def setVisible(self, visible: bool) -> None: ...
    def flash_text(self, text: str, seconds: float = 1.5) -> None: ...


class _CaptureStatus(Protocol):
    target_name: str | None
    target_hwnd: int | None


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


class _Borderless(Protocol):
    """``display.BorderlessWindow``; tests pass a fake."""

    @property
    def applied(self) -> bool: ...
    def can_apply(self) -> bool: ...
    def apply(self) -> bool: ...
    def restore(self) -> bool: ...


def _win32_borderless(hwnd: int) -> _Borderless:
    from peeky.display.borderless import BorderlessWindow  # pywin32 only when used

    return BorderlessWindow(hwnd)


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
        user_themes: UserThemesSource | None = None,
        borderless_factory: Callable[[int], _Borderless] | None = None,
    ) -> None:
        """``user_themes`` reads the saved user themes; ``borderless_factory`` makes a
        ``BorderlessWindow`` for a window handle. Tests pass fakes for both."""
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
        self._user_themes = _disk_user_themes if user_themes is None else user_themes
        self._missing_themes_logged: set[str] = set()
        self._borderless_factory = (
            _win32_borderless if borderless_factory is None else borderless_factory
        )
        self._borderless: dict[int, _Borderless] = {}
        self._auto_tried: set[int] = set()
        self._display_source: Callable[[], DisplayStatus | None] | None = None
        self._display_check_opener: Callable[[], None] | None = None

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

    def set_display_check_opener(self, opener: Callable[[], None] | None) -> None:
        """What ``open_display_check`` runs: the display check dialog (M9.5)."""
        self._display_check_opener = opener

    def set_display_source(self, source: Callable[[], DisplayStatus | None] | None) -> None:
        """Where the display status comes from: ``OverlayWindow.display_status``."""
        self._display_source = source

    def hotkey_handlers(self) -> dict[HotkeyAction, Callable[[], None]]:
        return {
            HotkeyAction.TOGGLE_OVERLAY: self.toggle_overlay,
            HotkeyAction.TOGGLE_CLICK_THROUGH: self.toggle_click_through,
            HotkeyAction.OPEN_SETTINGS: self.open_settings,
            HotkeyAction.RECORD: self.toggle_recording,
            HotkeyAction.BENCHMARK: self.start_benchmark,
            HotkeyAction.NEXT_THEME: self.next_theme,
        }

    # --- actions --------------------------------------------------------------------

    def toggle_overlay(self) -> None:
        settings = self._store.update(overlay_visible=not self.settings.overlay_visible)
        self._effective = self._effective.model_copy(
            update={"overlay_visible": settings.overlay_visible}
        )
        self._overlay.setVisible(settings.overlay_visible)
        logger.info("Overlay {}", "shown" if settings.overlay_visible else "hidden")
        self._notify(settings)

    def toggle_click_through(self) -> None:
        """Off = the tile can be dragged with the mouse; on = clicks reach the game."""
        settings = self._store.update(click_through=not self.settings.click_through)
        self._effective = self._effective.model_copy(
            update={"click_through": settings.click_through}
        )
        self._overlay.set_click_through(settings.click_through)
        logger.info("Click-through {}", "on" if settings.click_through else "off (draggable)")
        self._notify(settings)

    def on_position_dragged(self, position: FreePosition) -> None:
        """Save where the tile was dragged to; the overlay already shows it there."""
        settings = self._store.update(free_position=position)
        self._effective = self._effective.model_copy(update={"free_position": position})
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

    def open_display_check(self) -> None:
        if self._display_check_opener is None:
            logger.info("Anzeige-Check nicht verbunden")
            return
        self._display_check_opener()

    # --- display (M9) -----------------------------------------------------------------

    def display_status(self) -> DisplayStatus:
        """The overlay's display status; without a source only the capture's target."""
        status = None if self._display_source is None else self._display_source()
        if status is not None:
            return status
        capture = None if self._capture is None else self._capture.status()
        if capture is None:
            return DisplayStatus()
        return DisplayStatus(target=capture.target_name, hwnd=capture.target_hwnd)

    def _target_hwnd(self) -> int | None:
        if self._capture is None:
            return None
        return self._capture.status().target_hwnd

    def _window(self, hwnd: int) -> _Borderless:
        window = self._borderless.get(hwnd)
        if window is None:
            window = self._borderless_factory(hwnd)
            self._borderless[hwnd] = window
        return window

    def borderless_applied(self) -> bool:
        """``True`` while Peeky made the current target's window borderless."""
        hwnd = self._target_hwnd()
        window = None if hwnd is None else self._borderless.get(hwnd)
        return window is not None and window.applied

    def target_windowed(self) -> bool | None:
        """``True`` if the target's window has a frame or title bar (window mode);
        ``None`` without a known window. Reads the style only, changes nothing."""
        hwnd = self._target_hwnd()
        if hwnd is None:
            return None
        return self._window(hwnd).can_apply()

    def make_borderless(self) -> str:
        """Make the current target's window borderless. Returns a German result line.

        Only in window mode. Likely exclusive fullscreen gets the explanation instead,
        because that cannot be changed from outside.
        """
        hwnd = self._target_hwnd()
        if hwnd is None:
            return BORDERLESS_NO_WINDOW
        window = self._window(hwnd)
        if window.applied:
            return BORDERLESS_ALREADY
        if self.display_status().exclusive:
            return BORDERLESS_EXCLUSIVE
        if not window.can_apply():
            return BORDERLESS_NOT_WINDOWED
        if not window.apply():
            return BORDERLESS_FAILED
        logger.info("Borderless applied to the window of {}", self._target_name)
        return BORDERLESS_DONE

    def restore_window(self) -> str:
        """Put the current target's window back as it was before ``make_borderless``."""
        hwnd = self._target_hwnd()
        window = None if hwnd is None else self._borderless.get(hwnd)
        if window is None or not window.applied:
            return RESTORE_NOTHING
        window.restore()
        return RESTORE_DONE

    def restore_all(self) -> None:
        """When Peeky ends: restore every window it made borderless and that still exists."""
        for window in self._borderless.values():
            if window.applied:
                window.restore()
        self._borderless.clear()

    def auto_borderless(self) -> bool:
        """``True`` if the current target's profile has "Randlos automatisch"."""
        profile = find_profile(self._store.settings, self._target_name)
        return profile is not None and profile.borderless_auto

    def set_auto_borderless(self, enabled: bool) -> bool:
        """Switch "Randlos automatisch" in the target's profile (made if missing).

        ``False`` without a target (nothing saved). Switching it on applies it now.
        """
        name = self._target_name
        if name is None:
            logger.info("No target process; borderless profile not saved")
            return False
        updated = with_borderless_auto(self._store.settings, name, enabled)
        self._store.update(profiles=updated.profiles)
        logger.info("Borderless automatically for {}: {}", name, "on" if enabled else "off")
        if enabled:
            self._try_auto_borderless(self._target_hwnd())
        return True

    def on_target_window(self, hwnd: int | None) -> None:
        """The overlay saw a new window handle of the target (M7.3 "Randlos automatisch")."""
        self._try_auto_borderless(hwnd)

    def _try_auto_borderless(self, hwnd: int | None) -> None:
        """Apply the profile's borderless once per window handle, only in window mode."""
        if hwnd is None or hwnd in self._auto_tried or not self.auto_borderless():
            return
        window = self._window(hwnd)
        if window.applied:
            return
        if not window.can_apply():
            # Not (yet) windowed: try again when the handle changes, not every tick.
            self._auto_tried.add(hwnd)
            logger.info("Borderless automatically skipped for {}: not windowed", hwnd)
            return
        self._auto_tried.add(hwnd)
        if window.apply():
            logger.info("Borderless automatically applied for {}", self._target_name)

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

    def next_theme(self) -> str | None:
        """Save the next favorite theme and show it; the tile flashes its name for 1,5 s.

        Starts from the theme the overlay shows. Favorites with no theme of that name are
        skipped. Like ``apply`` it saves ``style`` and ``theme_name``, but without the
        dialog. The overlay keeps a profile's layout and corner; only the look changes.
        Returns the theme name, or ``None`` when no favorite exists (logged).
        """
        user = self._user_themes()
        settings = self.settings
        name = next_favorite(
            self._effective.theme_name, settings.favorite_themes, theme_names(user)
        )
        style = None if name is None else find_theme(name, user)
        if name is None or style is None:
            logger.info("No favorite theme available; theme hotkey ignored")
            return None
        new = self._store.update(style=style, theme_name=name)
        self._effective = self._effective.model_copy(update={"style": style, "theme_name": name})
        self._overlay.apply_settings(self._effective)
        self._overlay.flash_text(name, seconds=THEME_FLASH_S)
        logger.info("Theme switched to {}", name)
        self._notify(new)
        return name

    def on_target(self, name: str | None) -> None:
        """The overlay saw a new target name. Lay that game's profile over the tile.

        The store keeps the global settings. The overlay receives a copy whose layout,
        corner and hint switches come from the profile, or the store settings when the
        name has none. A profile also clears the dragged position on that copy only.
        A profile theme replaces the look on that copy; an unknown theme name keeps
        the general look and is logged once per name.
        """
        self._target_name = name
        settings = self._store.settings
        profile = find_profile(settings, name)
        user = self._user_themes() if profile is not None and profile.theme else ()
        effective = for_overlay(settings, name, user)
        missing = missing_profile_theme(settings, name, user)
        if missing is not None and missing not in self._missing_themes_logged:
            self._missing_themes_logged.add(missing)
            logger.warning("Profile theme {} not found; using the general look", missing)
        self._effective = effective
        self._overlay.apply_settings(effective)
        self._try_auto_borderless(self._target_hwnd())

    def save_profile(self) -> str | None:
        """Store the effective layout, corner, hint switches and theme under the target.

        The theme is stored only when the shown look is an unedited theme other than the
        general look (``profiles.profile_theme``).

        Returns the target name, or ``None`` when there is no target and nothing was
        written (one line is logged). The tray shows either result.
        """
        name = self._target_name
        if name is None:
            logger.info("No target process; profile not saved")
            return None
        updated = with_profile(self._store.settings, name, self._effective)
        self._store.update(profiles=updated.profiles)
        logger.info("Saved profile for {}", name)
        return name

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
