"""Game profiles: one set of overlay choices per process name (M7.3, M8.8, M9.2). No Qt.

A profile stores layout, corner, the hint switches, optionally a theme name and the
switch "Randlos automatisch" (``borderless_auto``). It does not store a position or an
opacity. ``borderless_auto`` is set from the display check (``with_borderless_auto``);
saving a profile from the tray keeps it. The key in ``Settings.profiles``
is the process name; lookup ignores case. No match → ``None``.

A profile theme is looked up with ``themes.find_theme`` (built-in, then user themes).
An unknown name keeps the general look; the caller logs that. Saving a profile stores
the shown theme only when the look is a theme of its own: ``theme_name`` without
"(geändert)" and a style that differs from the general one. Otherwise ``None``, so the
profile follows later changes of the general look.

Applying a profile builds a new ``Settings`` for the overlay only. The stored settings
stay as they are, so the next game without a profile keeps the general values. A
profile field that is ``None`` keeps the general value. A corner from a profile drops a
dragged position on that overlay object (``free_position=None``) and leaves the stored
position untouched; a profile without a corner keeps the dragged position.
"""

from __future__ import annotations

from peeky.settings.model import GameProfile, Settings
from peeky.settings.themes import UserThemes, find_theme

_CHANGED_SUFFIX = " (geändert)"

# Fields a profile is allowed to override. Everything else stays global.
PROFILE_FIELDS = (
    "layout",
    "corner",
    "hints_enabled",
    "hint_low",
    "hint_temp",
    "hint_throttle",
    "hint_playtime",
    "hint_vsync",
    "hint_fullscreen",
    "hint_presentmon",
)


def find_profile(settings: Settings, name: str | None) -> GameProfile | None:
    """The profile for ``name``, compared without case. ``None`` if there is no match."""
    if name is None:
        return None
    folded = name.casefold()
    for key, profile in settings.profiles.items():
        if key.casefold() == folded:
            return profile
    return None


def for_overlay(settings: Settings, name: str | None, user_themes: UserThemes = ()) -> Settings:
    """Settings the overlay should show for ``name``.

    Without a profile this is ``settings`` itself. With a profile, only the profile
    fields that are set change. ``free_position`` is cleared on the returned object only
    when the profile sets a corner. A known profile theme replaces ``style`` and
    ``theme_name``; an unknown one changes nothing.
    """
    profile = find_profile(settings, name)
    if profile is None:
        return settings
    overrides: dict[str, object] = {
        field: getattr(profile, field)
        for field in PROFILE_FIELDS
        if getattr(profile, field) is not None
    }
    if profile.theme is not None:
        style = find_theme(profile.theme, user_themes)
        if style is not None:
            overrides["style"] = style
            overrides["theme_name"] = profile.theme
    if profile.corner is not None:
        overrides["free_position"] = None
    if not overrides:
        return settings
    return settings.model_copy(update=overrides)


def missing_profile_theme(
    settings: Settings, name: str | None, user_themes: UserThemes = ()
) -> str | None:
    """The theme name of ``name``'s profile when no theme has that name, else ``None``."""
    profile = find_profile(settings, name)
    if profile is None or profile.theme is None:
        return None
    if find_theme(profile.theme, user_themes) is not None:
        return None
    return profile.theme


def profile_theme(settings: Settings, source: Settings) -> str | None:
    """Theme name to store in a profile saved from ``source`` (what the overlay shows).

    ``None`` when the look is the general one or was edited by hand ("(geändert)").
    """
    if source.style == settings.style or source.theme_name.endswith(_CHANGED_SUFFIX):
        return None
    return source.theme_name


def with_profile(settings: Settings, name: str, source: Settings) -> Settings:
    """``settings`` with the profile for ``name`` replaced by the profile fields of ``source``.

    A key that differs only by case is replaced, so one process keeps one profile. The
    theme comes from ``profile_theme``. ``borderless_auto`` of an existing profile stays.
    """
    old = find_profile(settings, name)
    fields = {field: getattr(source, field) for field in PROFILE_FIELDS}
    profile = GameProfile(
        **fields,
        theme=profile_theme(settings, source),
        borderless_auto=old is not None and old.borderless_auto,
    )
    return _replace_profile(settings, name, profile)


def with_borderless_auto(settings: Settings, name: str, enabled: bool) -> Settings:
    """``settings`` with "Randlos automatisch" for ``name`` switched to ``enabled``.

    Without a profile a new one is made that sets nothing else (layout, corner, hints and
    theme ``None``), so the overlay keeps following the general settings and a dragged
    position stays.
    """
    old = find_profile(settings, name) or GameProfile()
    return _replace_profile(settings, name, old.model_copy(update={"borderless_auto": enabled}))


def _replace_profile(settings: Settings, name: str, profile: GameProfile) -> Settings:
    folded = name.casefold()
    profiles = {key: value for key, value in settings.profiles.items() if key.casefold() != folded}
    profiles[name] = profile
    return settings.model_copy(update={"profiles": profiles})
