import pytest
from pydantic import ValidationError

from peeky.settings import (
    LAYOUT_LABELS,
    Corner,
    FreePosition,
    Layout,
    Settings,
    settings_from_data,
)


def test_defaults_match_plan() -> None:
    s = Settings()
    assert s.overlay_visible is True
    assert s.click_through is True
    assert s.corner is Corner.TOP_LEFT
    assert s.free_position is None
    assert s.opacity == 0.85
    assert s.scale_percent == 100
    assert s.layout is Layout.STANDARD


def test_layout_labels_are_german() -> None:
    assert LAYOUT_LABELS[Layout.COMPACT] == "Kompakt"
    assert LAYOUT_LABELS[Layout.STANDARD] == "Standard"
    assert set(LAYOUT_LABELS) == set(Layout)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("opacity", 5),
        ("opacity", 0.1),
        ("scale_percent", 50),
        ("corner", "middle"),
        ("layout", "huge"),
    ],
)
def test_out_of_range_is_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate({field: value})


def test_free_position_must_be_fraction() -> None:
    with pytest.raises(ValidationError):
        FreePosition(x=1.5, y=0.2)
    assert Settings(free_position=FreePosition(x=0.5, y=0.25)).free_position.x == 0.5


def test_settings_are_immutable() -> None:
    with pytest.raises(ValidationError):
        Settings().opacity = 0.5  # type: ignore[misc]


def test_unknown_fields_are_ignored() -> None:
    s, problems = settings_from_data({"opacity": 0.5, "future_option": 1})
    assert s == Settings(opacity=0.5)
    assert problems == []


def test_invalid_field_falls_back_alone() -> None:
    s, problems = settings_from_data({"opacity": 5, "corner": "bottom_right", "scale_percent": 150})
    assert s.opacity == 0.85
    assert s.corner is Corner.BOTTOM_RIGHT
    assert s.scale_percent == 150
    assert len(problems) == 1
    assert problems[0].startswith("opacity")


def test_broken_free_position_falls_back_to_none() -> None:
    s, problems = settings_from_data({"free_position": {"x": 3.0, "y": 0.5}, "scale_percent": 110})
    assert s.free_position is None
    assert s.scale_percent == 110
    assert problems

    s, _ = settings_from_data({"free_position": "left"})
    assert s.free_position is None


def test_old_json_with_removed_hint_and_profile_fields_still_loads() -> None:
    settings, problems = settings_from_data(
        {
            "opacity": 0.4,
            "layout": "compact",
            "meme_mode": True,
            "hints_enabled": False,
            "hint_low": False,
            "hint_playtime": True,
            "playtime_minutes": 30,
            "benchmark_seconds": 120,
            "profiles": {"Game.exe": {"layout": "benchmark", "theme": "Neon"}},
        }
    )
    assert problems == []
    assert settings == Settings(opacity=0.4, layout=Layout.COMPACT)
    assert not hasattr(settings, "hints_enabled")
    assert not hasattr(settings, "profiles")
    assert not hasattr(settings, "benchmark_seconds")


def test_old_json_with_removed_style_and_theme_fields_still_loads() -> None:
    settings, problems = settings_from_data(
        {
            "opacity": 0.4,
            "style": {"background": "#000000FF", "text_effect": "outline", "width_px": 400},
            "theme_name": "Neon",
            "favorite_themes": ["Neon", "Minimal"],
        }
    )
    assert problems == []
    assert settings == Settings(opacity=0.4)
    assert not hasattr(settings, "style")
    assert not hasattr(settings, "theme_name")
    assert not hasattr(settings, "favorite_themes")


@pytest.mark.parametrize("layout", ["fps_only", "benchmark", "bar"])
def test_removed_layout_falls_back_to_standard(layout: str) -> None:
    settings, problems = settings_from_data({"layout": layout, "opacity": 0.4})
    assert settings == Settings(opacity=0.4)
    assert settings.layout is Layout.STANDARD
    assert len(problems) == 1


def test_old_json_with_removed_monitoring_options_still_loads() -> None:
    settings, problems = settings_from_data(
        {
            "opacity": 0.4,
            "metrics": {"fps": False, "ram": False},
            "offset_px": 8,
            "graph_frames": 500,
            "sensor_interval_ms": 500,
            "refresh_hz": 30,
            "gpu_temp_limit_c": 70,
            "cpu_temp_limit_c": 100,
            "pinned_process": "cs2.exe",
            "autostart": True,
            "first_run_done": True,
        }
    )
    assert problems == []
    assert settings == Settings(opacity=0.4)


def test_non_object_gives_defaults() -> None:
    s, problems = settings_from_data([1, 2, 3])
    assert s == Settings()
    assert problems


def test_input_data_is_not_modified() -> None:
    data = {"opacity": 5, "free_position": {"x": 3.0, "y": 0.5}}
    settings_from_data(data)
    assert data == {"opacity": 5, "free_position": {"x": 3.0, "y": 0.5}}
