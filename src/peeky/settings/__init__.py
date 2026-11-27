r"""pydantic settings in %APPDATA%\Peeky\settings.json and game profiles (M4, M7).

- ``model``: ``Settings`` with defaults and ranges, ``Corner``, ``Layout``, ``MetricToggles``,
  ``FreePosition``, German labels, and field-wise repair of loaded data (M4.1)
- ``store``: ``load_settings`` / ``save_settings`` (atomic) and ``SettingsStore`` (M4.1)
"""

from peeky.settings.model import (
    CORNER_LABELS,
    LAYOUT_LABELS,
    Corner,
    FreePosition,
    Layout,
    MetricToggles,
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
    "MetricToggles",
    "Settings",
    "SettingsStore",
    "default_settings_path",
    "load_settings",
    "save_settings",
    "settings_from_data",
]
