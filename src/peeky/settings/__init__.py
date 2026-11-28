r"""pydantic settings in %APPDATA%\Peeky\settings.json and game profiles (M4, M7).

- ``model``: ``Settings`` with defaults and ranges, ``Corner``, ``Layout``, ``MetricToggles``,
  ``GameProfile``, ``FreePosition``, German labels, and field-wise repair of loaded data
- ``profiles``: lookup and overlay settings per process name (M7.3)
- ``store``: ``load_settings`` / ``save_settings`` (atomic) and ``SettingsStore`` (M4.1)
"""

from peeky.settings.model import (
    CORNER_LABELS,
    LAYOUT_LABELS,
    Corner,
    FreePosition,
    GameProfile,
    Layout,
    MetricToggles,
    Settings,
    settings_from_data,
)
from peeky.settings.profiles import PROFILE_FIELDS, find_profile, for_overlay, with_profile
from peeky.settings.store import (
    SettingsStore,
    default_settings_path,
    load_settings,
    save_settings,
)

__all__ = [
    "CORNER_LABELS",
    "LAYOUT_LABELS",
    "PROFILE_FIELDS",
    "Corner",
    "FreePosition",
    "GameProfile",
    "Layout",
    "MetricToggles",
    "Settings",
    "SettingsStore",
    "default_settings_path",
    "find_profile",
    "for_overlay",
    "load_settings",
    "save_settings",
    "settings_from_data",
    "with_profile",
]
