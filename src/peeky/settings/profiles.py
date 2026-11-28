"""Game profiles: one set of overlay choices per process name (M7.3). No Qt.

A profile stores layout, corner and the hint switches. It does not store a theme,
a borderless mode, a position or an opacity. The key in ``Settings.profiles`` is the
process name; lookup ignores case. No match → ``None``.

Applying a profile builds a new ``Settings`` for the overlay only. The stored settings
stay as they are, so the next game without a profile keeps the general values. The
corner from a profile drops a dragged position on that overlay object
(``free_position=None``) and leaves the stored position untouched.
"""

from __future__ import annotations

from peeky.settings.model import GameProfile, Settings

# Fields a profile is allowed to override. Everything else stays global.
PROFILE_FIELDS = (
    "layout",
    "corner",
    "hints_enabled",
    "hint_low",
    "hint_temp",
    "hint_throttle",
    "hint_playtime",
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


def for_overlay(settings: Settings, name: str | None) -> Settings:
    """Settings the overlay should show for ``name``.

    Without a profile this is ``settings`` itself. With a profile, only the profile
    fields change, and ``free_position`` is cleared on the returned object.
    """
    profile = find_profile(settings, name)
    if profile is None:
        return settings
    overrides = {field: getattr(profile, field) for field in PROFILE_FIELDS}
    return settings.model_copy(update={**overrides, "free_position": None})


def with_profile(settings: Settings, name: str, source: Settings) -> Settings:
    """``settings`` with the profile for ``name`` replaced by the profile fields of ``source``.

    A key that differs only by case is replaced, so one process keeps one profile.
    """
    folded = name.casefold()
    profiles = {
        key: profile for key, profile in settings.profiles.items() if key.casefold() != folded
    }
    profiles[name] = GameProfile(**{field: getattr(source, field) for field in PROFILE_FIELDS})
    return settings.model_copy(update={"profiles": profiles})
