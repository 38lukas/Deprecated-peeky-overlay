"""Dialogs: settings (M4), sessions (M5).

- ``settings_form``: form values <-> ``Settings``, field bounds, hotkey hints (pure, M4.6)
- ``settings``: ``SettingsDialog`` and ``SettingsDialogHost`` (M4.6)
- ``session_data``: ``SessionLine``, ``session_line``, ``condense_frames`` (pure, M5.5)
- ``session_graph``: ``SessionGraph`` paints one condensed frametime series (M5.5)
- ``sessions``: ``SessionsDialog`` and ``SessionsDialogHost`` (M5.5)
"""

from peeky.dialogs.sessions import SessionsDialog, SessionsDialogHost
from peeky.dialogs.settings import SettingsDialog, SettingsDialogHost

__all__ = [
    "SessionsDialog",
    "SessionsDialogHost",
    "SettingsDialog",
    "SettingsDialogHost",
]
