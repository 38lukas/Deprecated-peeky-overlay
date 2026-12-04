r"""pydantic settings in %APPDATA%\Peeky\settings.json (M4).

- ``model``: ``Settings`` with defaults and ranges, ``Corner``, ``Layout``,
  ``FreePosition``, German labels, and field-wise repair of loaded data.
- ``store``: ``load_settings`` / ``save_settings`` (atomic) and ``SettingsStore`` (M4.1)
"""

from peeky.settings.model import (
    CORNER_LABELS,
    LAYOUT_LABELS,
    Corner,
    FreePosition,
    Layout,
    Settings,
    settings_from_data,
)
from peeky.settings.store import (
    SettingsStore,
    default_settings_path,
    load_settings,
    save_settings,
)

__all__ = [
    "CORNER_LABELS",
    "LAYOUT_LABELS",
    "Corner",
    "FreePosition",
    "Layout",
    "Settings",
    "SettingsStore",
    "default_settings_path",
    "load_settings",
    "save_settings",
    "settings_from_data",
]
