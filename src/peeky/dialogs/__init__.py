"""Dialogs: settings (M4), sessions (M5), display check (M8).

- ``settings_form``: form values <-> ``Settings``, field bounds, hotkey hints (pure, M4.6)
- ``settings``: ``SettingsDialog``, ``SettingsDialogHost`` and ``open_first_run`` (M4.6)
"""

from peeky.dialogs.settings import SettingsDialog, SettingsDialogHost, open_first_run

__all__ = ["SettingsDialog", "SettingsDialogHost", "open_first_run"]
