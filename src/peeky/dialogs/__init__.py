"""Dialogs: settings (M4), sessions (M5), appearance (M8), display check (M9).

- ``settings_form``: form values <-> ``Settings``, field bounds, hotkey hints (pure, M4.6)
- ``settings``: ``SettingsDialog``, ``SettingsDialogHost`` and ``open_first_run`` (M4.6)
- ``session_data``: ``SessionLine``, ``session_line``, ``condense_frames`` (pure, M5.5)
- ``session_graph``: ``SessionGraph`` paints one condensed frametime series (M5.5)
- ``sessions``: ``SessionsDialog`` and ``SessionsDialogHost`` (M5.5, findings M5.6, CSV M5.7)
- ``appearance_form``: appearance values <-> ``Settings``, bounds and group reset, no Qt (M8.7)
- ``display_check_data``: rows of the display check with ok/warn/unknown, no Qt (M9.5)
- ``display_check``: ``DisplayCheckDialog`` and ``DisplayCheckHost`` (M9.5)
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
from peeky.dialogs.display_check import DisplayCheckDialog, DisplayCheckHost
from peeky.dialogs.display_check_data import (
    CheckLevel,
    CheckRow,
    DisplayFacts,
    check_rows,
    fix_advice,
)
from peeky.dialogs.sessions import SessionsDialog, SessionsDialogHost
from peeky.dialogs.settings import SettingsDialog, SettingsDialogHost, open_first_run

__all__ = [
    "APPEARANCE_GROUPS",
    "AppearanceForm",
    "CheckLevel",
    "CheckRow",
    "DisplayCheckDialog",
    "DisplayCheckHost",
    "DisplayFacts",
    "SessionsDialog",
    "SessionsDialogHost",
    "SettingsDialog",
    "SettingsDialogHost",
    "appearance_from_settings",
    "apply_appearance",
    "check_rows",
    "fix_advice",
    "open_first_run",
    "reset_all",
    "reset_group",
    "settings_with_appearance",
    "style_bounds",
    "with_style_edit",
    "with_theme",
]
