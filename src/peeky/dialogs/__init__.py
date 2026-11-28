"""Dialogs: settings (M4), sessions (M5), display check (M8).

- ``settings_form``: form values <-> ``Settings``, field bounds, hotkey hints (pure, M4.6)
- ``settings``: ``SettingsDialog``, ``SettingsDialogHost`` and ``open_first_run`` (M4.6)
- ``session_data``: ``SessionLine``, ``session_line``, ``condense_frames`` (pure, M5.5)
- ``session_graph``: ``SessionGraph`` paints one condensed frametime series (M5.5)
- ``sessions``: ``SessionsDialog`` and ``SessionsDialogHost`` (M5.5, findings M5.6, CSV M5.7)
"""

from peeky.dialogs.sessions import SessionsDialog, SessionsDialogHost
from peeky.dialogs.settings import SettingsDialog, SettingsDialogHost, open_first_run

__all__ = [
    "SessionsDialog",
    "SessionsDialogHost",
    "SettingsDialog",
    "SettingsDialogHost",
    "open_first_run",
]
