from peeky.settings import (
    Corner,
    FreePosition,
    GameProfile,
    Layout,
    Settings,
    find_profile,
    for_overlay,
    settings_from_data,
    with_profile,
)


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
