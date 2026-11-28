r"""pydantic settings in %APPDATA%\Peeky\settings.json and game profiles (M4, M7, M8).

- ``model``: ``Settings`` with defaults and ranges, ``Corner``, ``Layout``, ``MetricToggles``,
  ``GameProfile``, ``FreePosition``, German labels, and field-wise repair of loaded data.
  ``style`` on ``Settings`` is the overlay look (M8.1).
- ``style``: ``OverlayStyle`` (theme "Peeky" when ``settings.json`` has no ``style``),
  colours, thresholds and metric order (M8.1)
- ``style_labels``: German labels for the appearance choices (M8.1)
- ``profiles``: lookup and overlay settings per process name, optional theme (M7.3, M8.8)
- ``store``: ``load_settings`` / ``save_settings`` (atomic) and ``SettingsStore`` (M4.1)
- ``themes``: built-in looks, theme lookup by name, the favorite cycle and display names
  (M8.6). No Qt, no files.
- ``theme_store``: theme JSON under %APPDATA%\Peeky\themes (M8.6)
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
from peeky.settings.profiles import (
    PROFILE_FIELDS,
    find_profile,
    for_overlay,
    missing_profile_theme,
    profile_theme,
    with_borderless_auto,
    with_profile,
)
from peeky.settings.store import (
    SettingsStore,
    default_settings_path,
    load_settings,
    save_settings,
)
from peeky.settings.style import (
    COLOR_FIELDS,
    METRIC_IDS,
    BackgroundShape,
    ColorTarget,
    FontWeight,
    FpsPlacement,
    GraphStyle,
    LabelStyle,
    OverlayStyle,
    TextEffect,
    ValueAlign,
    WidthMode,
    color_to_hex,
    normalize_metric_order,
    parse_color,
)
from peeky.settings.style_labels import (
    BACKGROUND_SHAPE_LABELS,
    COLOR_TARGET_LABELS,
    FONT_WEIGHT_LABELS,
    FPS_PLACEMENT_LABELS,
    GRAPH_STYLE_LABELS,
    LABEL_STYLE_LABELS,
    TEXT_EFFECT_LABELS,
    VALUE_ALIGN_LABELS,
    WIDTH_MODE_LABELS,
)
from peeky.settings.theme_store import (
    export_theme,
    import_theme,
    list_user_themes,
    sanitize_theme_filename,
    save_user_theme,
    theme_file,
    themes_dir,
    user_theme_path,
)
from peeky.settings.themes import (
    BUILTIN_THEME_NAMES,
    ThemeError,
    builtin_theme,
    builtin_themes,
    find_theme,
    font_warning,
    next_favorite,
    theme_display_name,
    theme_names,
)

__all__ = [
    "BACKGROUND_SHAPE_LABELS",
    "BUILTIN_THEME_NAMES",
    "COLOR_FIELDS",
    "COLOR_TARGET_LABELS",
    "CORNER_LABELS",
    "FONT_WEIGHT_LABELS",
    "FPS_PLACEMENT_LABELS",
    "GRAPH_STYLE_LABELS",
    "LABEL_STYLE_LABELS",
    "LAYOUT_LABELS",
    "METRIC_IDS",
    "PROFILE_FIELDS",
    "TEXT_EFFECT_LABELS",
    "VALUE_ALIGN_LABELS",
    "WIDTH_MODE_LABELS",
    "BackgroundShape",
    "ColorTarget",
    "Corner",
    "FontWeight",
    "FpsPlacement",
    "FreePosition",
    "GameProfile",
    "GraphStyle",
    "LabelStyle",
    "Layout",
    "MetricToggles",
    "OverlayStyle",
    "Settings",
    "SettingsStore",
    "TextEffect",
    "ThemeError",
    "ValueAlign",
    "WidthMode",
    "builtin_theme",
    "builtin_themes",
    "color_to_hex",
    "default_settings_path",
    "export_theme",
    "find_profile",
    "find_theme",
    "font_warning",
    "for_overlay",
    "import_theme",
    "list_user_themes",
    "load_settings",
    "missing_profile_theme",
    "next_favorite",
    "normalize_metric_order",
    "parse_color",
    "profile_theme",
    "sanitize_theme_filename",
    "save_settings",
    "save_user_theme",
    "settings_from_data",
    "theme_display_name",
    "theme_file",
    "theme_names",
    "themes_dir",
    "user_theme_path",
    "with_borderless_auto",
    "with_profile",
]
