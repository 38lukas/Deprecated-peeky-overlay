"""Built-in overlay looks and theme-name helpers (M8.6).

Pure: no Qt and no files. A theme is only a look (``OverlayStyle``). Position, hotkeys,
opacity, scale and the process name stay on ``Settings``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from peeky.settings.style import BackgroundShape, FontWeight, OverlayStyle, TextEffect

_CHANGED_SUFFIX = " (geändert)"


class ThemeError(Exception):
    """Unknown theme name, or a theme file that cannot be loaded."""


_BUILTIN: tuple[tuple[str, OverlayStyle], ...] = (
    ("Peeky", OverlayStyle()),
    (
        "Minimal",
        OverlayStyle(
            background="#00000000",
            background_shape=BackgroundShape.NONE,
            text="#FFFFFFFF",
            accent="#FFFFFFFF",
            label="#FFFFFFCC",
            text_effect=TextEffect.OUTLINE,
            effect="#000000FF",
            outline_px=2,
            border_px=0,
        ),
    ),
    (
        "Hell",
        OverlayStyle(
            background="#F4F5F7F2",
            text="#1A1A1EFF",
            accent="#1A1A1EFF",
            label="#4A4E57FF",
            good="#1B7F4AFF",
            warn="#8A6200FF",
            bad="#B00020FF",
            graph_reference="#1A1A1E66",
            graph_fill="#1A1A1E14",
            effect="#FFFFFFFF",
        ),
    ),
    (
        "Hoher Kontrast",
        OverlayStyle(
            background="#000000FF",
            text="#FFFFFFFF",
            label="#FFFF00FF",
            accent="#FFFF00FF",
            good="#FFFFFFFF",
            warn="#FFFF00FF",
            bad="#FFD000FF",
            border="#FFFF00FF",
            border_px=2,
            font_weight=FontWeight.BOLD,
            process_pt=12,
            fps_pt=32,
            value_pt=14,
            label_pt=14,
        ),
    ),
    (
        "Farbenblind",
        OverlayStyle(good="#0072B2FF", warn="#E69F00FF", bad="#CC79A7FF"),
    ),
    (
        "Terminal",
        OverlayStyle(
            background="#000000FF",
            text="#33FF66FF",
            accent="#33FF66FF",
            label="#1F9E45FF",
            good="#33FF66FF",
            warn="#D6FF4AFF",
            bad="#FF5C5CFF",
            font_family="Consolas",
            graph_reference="#33FF6644",
            graph_fill="#33FF6614",
        ),
    ),
    (
        "Neon",
        OverlayStyle(
            background="#140818F0",
            text="#F2E9FFFF",
            label="#C080FFFF",
            accent="#00F0FFFF",
            good="#00F0FFFF",
            warn="#FFD000FF",
            bad="#FF2BD6FF",
            border="#FF2BD6FF",
            border_px=1,
            graph_fill="#00F0FF22",
        ),
    ),
)

BUILTIN_THEME_NAMES: tuple[str, ...] = tuple(name for name, _style in _BUILTIN)
_BY_NAME: dict[str, OverlayStyle] = dict(_BUILTIN)


def builtin_theme(name: str) -> OverlayStyle:
    """Return one built-in look. Unknown names raise ``ThemeError``."""
    try:
        return _BY_NAME[name]
    except KeyError:
        raise ThemeError(f"unknown theme {name!r}") from None


def builtin_themes() -> tuple[tuple[str, OverlayStyle], ...]:
    """Built-in themes in display order, each pair ``(name, style)``."""
    return _BUILTIN


UserThemes = Sequence[tuple[str, OverlayStyle]]


def find_theme(name: str, user_themes: UserThemes = ()) -> OverlayStyle | None:
    """The look named ``name``: a built-in theme first, then a user theme. ``None`` if unknown.

    The one place that turns a theme name into a style (hotkey, game profiles). The caller
    reads the user themes (``theme_store.list_user_themes``); this function opens no file.
    """
    style = _BY_NAME.get(name)
    if style is not None:
        return style
    for user_name, user_style in user_themes:
        if user_name == name:
            return user_style
    return None


def theme_names(user_themes: UserThemes = ()) -> tuple[str, ...]:
    """Built-in names, then user names that are not taken yet. ``find_theme`` finds each."""
    names = list(BUILTIN_THEME_NAMES)
    for name, _style in user_themes:
        if name not in names:
            names.append(name)
    return tuple(names)


def numbered_theme_name(name: str, number: int) -> str:
    """``name`` for ``number`` 1, else ``"name (number)"``: the collision rule of M8.6."""
    return name if number <= 1 else f"{name} ({number})"


def font_warning(family: str, installed: Iterable[str]) -> str | None:
    """German hint when ``family`` is not installed, or ``None`` when it is.

    Matching ignores case. Does not call Qt; the caller passes the installed families.
    """
    folded = family.casefold()
    if any(name.casefold() == folded for name in installed):
        return None
    return f"Schrift „{family}“ ist nicht installiert. Peeky nutzt Segoe UI."


def next_favorite(current: str, favorites: Sequence[str], available: Sequence[str]) -> str | None:
    """Next favorite that is available, wrapping around.

    Favorites missing from ``available`` are skipped. An unknown ``current`` returns the
    first available favorite. ``None`` when no favorite is available.
    """
    available_names = set(available)
    usable = [name for name in favorites if name in available_names]
    if not usable:
        return None
    try:
        index = usable.index(current)
    except ValueError:
        return usable[0]
    return usable[(index + 1) % len(usable)]


def theme_display_name(name: str, style: OverlayStyle, reference: OverlayStyle | None) -> str:
    """Format a theme label. This only returns text; it does not change ``style``.

    When ``reference`` is set and ``style`` equals it, one trailing ``" (geändert)"`` is
    removed and nothing is added. Otherwise the label ends with that suffix, still after
    removing one trailing copy so it is not doubled.
    """
    base = name.removesuffix(_CHANGED_SUFFIX)
    if reference is not None and style == reference:
        return base
    return f"{base}{_CHANGED_SUFFIX}"
