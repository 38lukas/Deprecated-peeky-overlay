from peeky.settings import (
    Corner,
    FreePosition,
    GameProfile,
    Layout,
    OverlayStyle,
    Settings,
    builtin_theme,
    find_profile,
    find_theme,
    for_overlay,
    missing_profile_theme,
    profile_theme,
    settings_from_data,
    theme_names,
    with_borderless_auto,
    with_profile,
)

MINE = OverlayStyle(text="#FF0000FF")


def _base() -> Settings:
    return Settings(
        layout=Layout.STANDARD,
        opacity=0.5,
        free_position=FreePosition(x=0.2, y=0.3),
        profiles={
            "Game.exe": GameProfile(
                layout=Layout.FPS_ONLY,
                corner=Corner.BOTTOM_RIGHT,
                hint_low=False,
                hint_playtime=True,
            )
        },
    )


def test_lookup_ignores_case_and_unknown_is_none() -> None:
    settings = _base()
    found = find_profile(settings, "game.EXE")
    assert found is not None
    assert found.layout is Layout.FPS_ONLY
    assert find_profile(settings, "nope.exe") is None
    assert find_profile(settings, None) is None


def test_overlay_gets_the_profile_and_the_store_object_stays() -> None:
    settings = _base()
    shown = for_overlay(settings, "GAME.exe")
    assert shown.layout is Layout.FPS_ONLY
    assert shown.corner is Corner.BOTTOM_RIGHT
    assert shown.hint_low is False
    assert shown.hint_playtime is True
    assert shown.free_position is None
    assert shown.opacity == 0.5
    assert settings.layout is Layout.STANDARD
    assert settings.free_position == FreePosition(x=0.2, y=0.3)
    assert for_overlay(settings, "other.exe") is settings


def test_saving_replaces_a_case_variant() -> None:
    settings = _base()
    shown = for_overlay(settings, "Game.exe")
    saved = with_profile(settings, "game.exe", shown)
    assert list(saved.profiles) == ["game.exe"]
    assert saved.profiles["game.exe"].layout is Layout.FPS_ONLY
    assert saved.profiles["game.exe"].hint_low is False
    assert saved.layout is Layout.STANDARD


def test_profile_round_trip_and_a_bad_layout_falls_back_alone() -> None:
    settings = _base()
    loaded, problems = settings_from_data(settings.model_dump(mode="json"))
    assert problems == []
    assert loaded == settings

    repaired, problems = settings_from_data(
        {"profiles": {"Game.exe": {"layout": "nope"}}, "opacity": 0.4}
    )
    assert repaired.opacity == 0.4
    assert repaired.profiles["Game.exe"].layout is Layout.STANDARD
    assert problems


def test_find_theme_prefers_builtin_then_user_themes() -> None:
    user = (("Mein", MINE), ("Hell", MINE))
    assert find_theme("Hell", user) == builtin_theme("Hell")
    assert find_theme("Mein", user) == MINE
    assert find_theme("Mein") is None
    assert find_theme("nope", user) is None
    names = theme_names(user)
    assert names[0] == "Peeky"
    assert names.count("Hell") == 1
    assert names[-1] == "Mein"


def test_profile_theme_replaces_the_look_on_the_overlay_only() -> None:
    settings = _base().model_copy(
        update={"profiles": {"Game.exe": GameProfile(theme="Mein", layout=Layout.COMPACT)}}
    )
    shown = for_overlay(settings, "game.exe", (("Mein", MINE),))
    assert shown.style == MINE
    assert shown.theme_name == "Mein"
    assert shown.layout is Layout.COMPACT
    assert settings.style == OverlayStyle()
    assert settings.theme_name == "Peeky"
    assert missing_profile_theme(settings, "game.exe", (("Mein", MINE),)) is None


def test_unknown_profile_theme_keeps_the_general_look() -> None:
    settings = _base().model_copy(update={"profiles": {"Game.exe": GameProfile(theme="Weg")}})
    shown = for_overlay(settings, "Game.exe")
    assert shown.style == settings.style
    assert shown.theme_name == "Peeky"
    assert missing_profile_theme(settings, "Game.exe") == "Weg"
    assert missing_profile_theme(settings, "other.exe") is None
    assert missing_profile_theme(_base(), "Game.exe") is None


def test_profile_without_theme_is_backwards_compatible() -> None:
    loaded, problems = settings_from_data({"profiles": {"Game.exe": {"layout": "compact"}}})
    assert problems == []
    assert loaded.profiles["Game.exe"].theme is None
    assert GameProfile(theme="  ").theme is None


def test_saved_theme_only_for_an_unedited_look_of_its_own() -> None:
    settings = _base()
    assert profile_theme(settings, settings) is None
    neon = settings.model_copy(update={"style": builtin_theme("Neon"), "theme_name": "Neon"})
    assert profile_theme(settings, neon) == "Neon"
    edited = neon.model_copy(update={"theme_name": "Neon (geändert)"})
    assert profile_theme(settings, edited) is None
    saved = with_profile(settings, "Game.exe", neon)
    assert saved.profiles["Game.exe"].theme == "Neon"
    assert with_profile(settings, "Game.exe", settings).profiles["Game.exe"].theme is None


def test_borderless_auto_defaults_off_and_is_not_an_overlay_field() -> None:
    assert GameProfile().borderless_auto is False
    assert "borderless_auto" not in Settings.model_fields


def test_with_borderless_auto_makes_a_profile_from_the_general_settings() -> None:
    settings = Settings(layout=Layout.COMPACT, hint_vsync=False)
    new = with_borderless_auto(settings, "Game.exe", True)
    profile = find_profile(new, "game.exe")
    assert profile is not None
    assert profile.borderless_auto
    assert profile.layout is Layout.COMPACT
    assert profile.hint_vsync is False
    # The overlay looks the same as before.
    shown = for_overlay(new, "Game.exe")
    assert (shown.layout, shown.hint_vsync) == (settings.layout, settings.hint_vsync)


def test_saving_a_profile_keeps_borderless_auto() -> None:
    settings = with_borderless_auto(Settings(), "Game.exe", True)
    saved = with_profile(settings, "GAME.exe", Settings(layout=Layout.FPS_ONLY))
    assert list(saved.profiles) == ["GAME.exe"]
    assert saved.profiles["GAME.exe"].borderless_auto is True
    assert saved.profiles["GAME.exe"].layout is Layout.FPS_ONLY
    off = with_borderless_auto(saved, "game.exe", False)
    assert off.profiles["game.exe"].borderless_auto is False
    assert off.profiles["game.exe"].layout is Layout.FPS_ONLY


def test_profile_carries_the_new_hint_switches() -> None:
    settings = Settings(profiles={"Game.exe": GameProfile(hint_vsync=False)})
    assert for_overlay(settings, "Game.exe").hint_vsync is False
    assert for_overlay(settings, "Game.exe").hint_fullscreen is True
