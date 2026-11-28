import pytest
from pydantic import ValidationError

from peeky.settings import (
    LAYOUT_LABELS,
    Corner,
    FreePosition,
    Layout,
    MetricToggles,
    OverlayStyle,
    Settings,
    settings_from_data,
)


def test_defaults_match_plan() -> None:
    s = Settings()
    assert s.overlay_visible is True
    assert s.click_through is True
    assert s.corner is Corner.TOP_LEFT
    assert s.offset_px == 24
    assert s.free_position is None
    assert s.opacity == 0.85
    assert s.scale_percent == 100
    assert s.layout is Layout.STANDARD
    assert s.graph_frames == 240
    assert s.sensor_interval_ms == 1000
    assert s.refresh_hz == 20
    assert s.pinned_process is None
    assert s.meme_mode is False
    assert s.hints_enabled is True
    assert s.hint_low is True
    assert s.hint_temp is True
    assert s.hint_throttle is True
    assert s.hint_playtime is False
    assert s.gpu_temp_limit_c == 83
    assert s.cpu_temp_limit_c == 90
    assert s.playtime_minutes == 120
    assert s.autostart is False
    assert s.profiles == {}
    assert s.benchmark_seconds == 60
    assert s.first_run_done is False
    assert s.theme_name == "Peeky"
    assert s.favorite_themes == ("Peeky", "Minimal")
    assert s.style == OverlayStyle()
    assert all(MetricToggles().model_dump().values())


def test_layout_labels_are_german() -> None:
    assert LAYOUT_LABELS[Layout.FPS_ONLY] == "Nur FPS"
    assert LAYOUT_LABELS[Layout.COMPACT] == "Kompakt"
    assert LAYOUT_LABELS[Layout.BAR] == "Leiste"
    assert set(LAYOUT_LABELS) == set(Layout)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("opacity", 5),
        ("opacity", 0.1),
        ("scale_percent", 50),
        ("graph_frames", 10),
        ("sensor_interval_ms", 100),
        ("refresh_hz", 120),
        ("benchmark_seconds", 9),
        ("benchmark_seconds", 601),
        ("gpu_temp_limit_c", 49),
        ("gpu_temp_limit_c", 111),
        ("cpu_temp_limit_c", 49),
        ("playtime_minutes", 14),
        ("playtime_minutes", 721),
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


def test_blank_pinned_process_is_none() -> None:
    assert Settings(pinned_process="  ").pinned_process is None
    assert Settings(pinned_process=" game.exe ").pinned_process == "game.exe"


def test_settings_are_immutable() -> None:
    with pytest.raises(ValidationError):
        Settings().opacity = 0.5  # type: ignore[misc]


def test_unknown_fields_are_ignored() -> None:
    s, problems = settings_from_data({"opacity": 0.5, "future_option": 1, "metrics": {"x": 0}})
    assert s == Settings(opacity=0.5)
    assert problems == []


def test_invalid_field_falls_back_alone() -> None:
    s, problems = settings_from_data({"opacity": 5, "corner": "bottom_right", "refresh_hz": 30})
    assert s.opacity == 0.85
    assert s.corner is Corner.BOTTOM_RIGHT
    assert s.refresh_hz == 30
    assert len(problems) == 1
    assert problems[0].startswith("opacity")


def test_invalid_nested_value_keeps_siblings() -> None:
    s, problems = settings_from_data({"metrics": {"fps": "maybe", "ram": False}})
    assert s.metrics.fps is True
    assert s.metrics.ram is False
    assert len(problems) == 1


def test_broken_free_position_falls_back_to_none() -> None:
    s, problems = settings_from_data({"free_position": {"x": 3.0, "y": 0.5}, "offset_px": 10})
    assert s.free_position is None
    assert s.offset_px == 10
    assert problems

    s, _ = settings_from_data({"free_position": "left"})
    assert s.free_position is None


def test_old_json_without_hint_fields_keeps_defaults() -> None:
    settings, problems = settings_from_data(
        {"opacity": 0.4, "hints_enabled": False, "layout": "compact"}
    )
    assert problems == []
    assert settings.opacity == 0.4
    assert settings.hints_enabled is False
    assert settings.layout is Layout.COMPACT
    assert settings.hint_low is True
    assert settings.hint_playtime is False
    assert settings.gpu_temp_limit_c == 83
    assert settings.cpu_temp_limit_c == 90
    assert settings.playtime_minutes == 120
    assert settings.autostart is False
    assert settings.profiles == {}


def test_invalid_temperature_limit_falls_back_alone() -> None:
    settings, problems = settings_from_data({"gpu_temp_limit_c": 200, "cpu_temp_limit_c": 70})
    assert settings.gpu_temp_limit_c == 83
    assert settings.cpu_temp_limit_c == 70
    assert len(problems) == 1


def test_non_object_gives_defaults() -> None:
    s, problems = settings_from_data([1, 2, 3])
    assert s == Settings()
    assert problems


def test_input_data_is_not_modified() -> None:
    data = {"opacity": 5, "metrics": {"fps": "maybe"}}
    settings_from_data(data)
    assert data == {"opacity": 5, "metrics": {"fps": "maybe"}}
