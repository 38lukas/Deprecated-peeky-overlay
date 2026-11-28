"""Dialogs: settings (M4), sessions (M5), display check (M8).

- ``settings_form``: form values <-> ``Settings``, field bounds, hotkey hints (pure, M4.6)
- ``settings``: ``SettingsDialog``, ``SettingsDialogHost`` and ``open_first_run`` (M4.6)
- ``session_data``: ``SessionLine``, ``session_line``, ``condense_frames`` (pure, M5.5)
- ``session_graph``: ``SessionGraph`` paints one condensed frametime series (M5.5)
- ``sessions``: ``SessionsDialog`` and ``SessionsDialogHost`` (M5.5, findings M5.6, CSV M5.7)
- ``appearance_form``: appearance values <-> ``Settings``, bounds and group reset, no Qt (M8.7)
"""

from peeky.dialogs.appearance_form import (
    APPEARANCE_GROUPS,
    AppearanceForm,
    appearance_from_settings,
    apply_appearance,
    reset_all,
    reset_group,
    settings_with_appearance,
    style_bounds,
    with_style_edit,
    with_theme,
)
from peeky.dialogs.sessions import SessionsDialog, SessionsDialogHost
from peeky.dialogs.settings import SettingsDialog, SettingsDialogHost, open_first_run

__all__ = [
    "APPEARANCE_GROUPS",
    "AppearanceForm",
    "SessionsDialog",
    "SessionsDialogHost",
    "SettingsDialog",
    "SettingsDialogHost",
    "appearance_from_settings",
    "apply_appearance",
    "open_first_run",
    "reset_all",
    "reset_group",
    "settings_with_appearance",
    "style_bounds",
    "with_style_edit",
    "with_theme",
]
