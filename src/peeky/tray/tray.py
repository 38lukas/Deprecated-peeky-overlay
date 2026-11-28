"""Tray icon with its menu (M4.3, sessions in M5.5, about in M6.3, display check in M9.5).

Without a taskbar entry this is the normal way to quit. The menu only calls the
``TrayActions`` (the ``AppController``); ``sync`` puts the check marks in line with the
settings, also after a hotkey changed them. "Über Peeky" only shows text, so it is not
a tray action. "Anzeige-Check…" opens the display check (M9.5).
"""

from __future__ import annotations

from typing import Protocol

from loguru import logger
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QMessageBox, QSystemTrayIcon

from peeky.settings import Settings
from peeky.tray.about import about_text
from peeky.tray.icon import peeky_icon

TOOLTIP = "Peeky"
NO_GAME_MESSAGE = "Kein Spiel erkannt – Profil nicht gespeichert"
_MESSAGE_MS = 4000


def profile_message(name: str | None) -> str:
    """German tray balloon after "Profil für dieses Spiel speichern"."""
    if not name:
        return NO_GAME_MESSAGE
    return f"Profil für {name} gespeichert"


class TrayActions(Protocol):
    def toggle_overlay(self) -> None: ...
    def toggle_click_through(self) -> None: ...
    def open_settings(self) -> None: ...
    def open_sessions(self) -> None: ...
    def open_display_check(self) -> None: ...
    def save_profile(self) -> str | None:
        """Save the profile for the current game. Returns its name, ``None`` without one."""
        ...

    def quit(self) -> None: ...


class PeekyTray:
    def __init__(self, actions: TrayActions) -> None:
        self._actions = actions
        self.menu = QMenu()

        self.overlay_action = QAction("Overlay anzeigen", self.menu, checkable=True)
        self.overlay_action.setToolTip("Strg+Umschalt+F9")
        self.overlay_action.triggered.connect(lambda _checked=False: actions.toggle_overlay())
        self.click_through_action = QAction("Klicks durchlassen", self.menu, checkable=True)
        self.click_through_action.setToolTip(
            "Aus: Kachel lässt sich mit der Maus verschieben (Strg+Umschalt+F10)"
        )
        self.click_through_action.triggered.connect(
            lambda _checked=False: actions.toggle_click_through()
        )
        self.settings_action = QAction("Einstellungen…", self.menu)
        self.settings_action.triggered.connect(lambda _checked=False: actions.open_settings())
        self.profile_action = QAction("Profil für dieses Spiel speichern", self.menu)
        self.profile_action.triggered.connect(lambda _checked=False: self._save_profile())
        self.sessions_action = QAction("Sessions…", self.menu)
        self.sessions_action.triggered.connect(lambda _checked=False: actions.open_sessions())
        self.display_check_action = QAction("Anzeige-Check…", self.menu)
        self.display_check_action.triggered.connect(
            lambda _checked=False: actions.open_display_check()
        )
        self.about_action = QAction("Über Peeky", self.menu)
        self.about_action.triggered.connect(lambda _checked=False: self._show_about())
        self.quit_action = QAction("Beenden", self.menu)
        self.quit_action.triggered.connect(lambda _checked=False: actions.quit())

        self.menu.addAction(self.overlay_action)
        self.menu.addAction(self.click_through_action)
        self.menu.addSeparator()
        self.menu.addAction(self.settings_action)
        self.menu.addAction(self.profile_action)
        self.menu.addAction(self.sessions_action)
        self.menu.addAction(self.display_check_action)
        self.menu.addSeparator()
        self.menu.addAction(self.about_action)
        self.menu.addSeparator()
        self.menu.addAction(self.quit_action)
        self.menu.setToolTipsVisible(True)

        self.icon = QSystemTrayIcon(peeky_icon())
        self.icon.setToolTip(TOOLTIP)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._on_activated)

    def _show_about(self) -> None:
        """Show the version. No parent: the menu closes and must not take the box with it."""
        box = QMessageBox()
        box.setWindowTitle("Über Peeky")
        box.setIcon(QMessageBox.Icon.Information)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(about_text())
        box.exec()

    def _save_profile(self) -> str:
        """Save and tell the user in a tray balloon whether it worked. Returns the text."""
        result = self._actions.save_profile()
        name = result if isinstance(result, str) else None
        text = profile_message(name)
        icon = (
            QSystemTrayIcon.MessageIcon.Information if name else QSystemTrayIcon.MessageIcon.Warning
        )
        self.icon.showMessage(TOOLTIP, text, icon, _MESSAGE_MS)
        return text

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        """A double-click on the symbol opens the settings."""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._actions.open_settings()

    def show(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            logger.warning("No system tray available; quit Peeky with Ctrl+C in the console")
        self.icon.show()

    def hide(self) -> None:
        self.icon.hide()

    def sync(self, settings: Settings) -> None:
        """Set the check marks from the settings."""
        self.overlay_action.setChecked(settings.overlay_visible)
        self.click_through_action.setChecked(settings.click_through)
