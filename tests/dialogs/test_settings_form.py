import pytest
from pydantic import ValidationError

from peeky.dialogs.settings_form import (
    METRIC_LABELS,
    FormValues,
    field_bounds,
    form_from_settings,
    hotkey_hints,
    int_bounds,
    percent_bounds,
    settings_from_form,
)
from peeky.hotkeys.keys import HOTKEYS
from peeky.settings import Corner, FreePosition, GameProfile, Layout, MetricToggles, Settings


def _with(form: FormValues, **changes: object) -> FormValues:
    values = {name: getattr(form, name) for name in FormValues.__slots__}
    return FormValues(**{**values, **changes})


def test_every_metric_toggle_has_a_german_label() -> None:
    assert list(METRIC_LABELS) == list(MetricToggles.model_fields)
    assert METRIC_LABELS["low_01"] == "0,1%-Low"


def test_bounds_come_from_the_model() -> None:
    assert field_bounds("opacity") == (0.2, 1.0)
    assert percent_bounds("opacity") == (20, 100)
    assert int_bounds("scale_percent") == (75, 200)
    assert int_bounds("offset_px") == (0, 500)
    assert int_bounds("benchmark_seconds") == (10, 600)
    with pytest.raises(ValueError):
        field_bounds("layout")


def test_form_from_settings_shows_the_values() -> None:
    settings = Settings(
        layout=Layout.COMPACT,
        corner=Corner.BOTTOM_RIGHT,
        offset_px=40,
        opacity=0.5,
        scale_percent=150,
        pinned_process="cs2.exe",
        benchmark_seconds=90,
        metrics=MetricToggles(vram=False),
    )
    form = form_from_settings(settings)
    assert form.layout is Layout.COMPACT
    assert form.corner is Corner.BOTTOM_RIGHT
    assert (form.offset_px, form.opacity_percent, form.scale_percent) == (40, 50, 150)
    assert form.pinned_process == "cs2.exe"
    assert form.benchmark_seconds == 90
    assert form.metrics["vram"] is False
    assert form.metrics["fps"] is True
    assert form_from_settings(Settings()).pinned_process == ""


def test_round_trip_changes_nothing() -> None:
    settings = Settings(free_position=FreePosition(x=0.3, y=0.4), opacity=0.85)
    assert settings_from_form(form_from_settings(settings), settings) == settings


def test_form_values_become_settings() -> None:
    current = Settings()
    form = form_from_settings(current)
    new = settings_from_form(
        _with(
            form,
            metrics={**form.metrics, "graph": False, "ram": False},
            layout=Layout.BENCHMARK,
            offset_px=10,
            opacity_percent=60,
            scale_percent=125,
            pinned_process="  game.exe ",
            benchmark_seconds=45,
        ),
        current,
    )
    assert new.metrics == MetricToggles(graph=False, ram=False)
    assert new.layout is Layout.BENCHMARK
    assert (new.offset_px, new.opacity, new.scale_percent) == (10, 0.6, 125)
    assert new.pinned_process == "game.exe"
    assert new.benchmark_seconds == 45


@pytest.mark.parametrize("text", ["", "   "])
def test_blank_process_name_means_automatic(text: str) -> None:
    current = Settings(pinned_process="cs2.exe")
    form = _with(form_from_settings(current), pinned_process=text)
    assert settings_from_form(form, current).pinned_process is None


def test_other_corner_drops_free_position() -> None:
    current = Settings(free_position=FreePosition(x=0.5, y=0.5))
    form = form_from_settings(current)
    assert settings_from_form(form, current).free_position == current.free_position
    moved = settings_from_form(_with(form, corner=Corner.BOTTOM_LEFT), current)
    assert moved.corner is Corner.BOTTOM_LEFT
    assert moved.free_position is None


def test_reset_position_drops_free_position() -> None:
    current = Settings(free_position=FreePosition(x=0.5, y=0.5))
    form = _with(form_from_settings(current), reset_position=True)
    new = settings_from_form(form, current)
    assert new.free_position is None
    assert new.corner is current.corner


def test_hint_fields_round_trip_and_profiles_stay() -> None:
    profile = GameProfile(layout=Layout.COMPACT, hint_playtime=True)
    current = Settings(
        profiles={"Game.exe": profile},
        hint_playtime=True,
        playtime_minutes=30,
        gpu_temp_limit_c=80,
        meme_mode=True,
        autostart=True,
        overlay_visible=False,
    )
    form = form_from_settings(current)
    assert form.hint_playtime is True
    assert form.playtime_minutes == 30
    assert form.gpu_temp_limit_c == 80
    assert form.meme_mode is True
    assert form.autostart is True
    assert (form.hint_vsync, form.hint_fullscreen, form.hint_presentmon) == (True, True, True)
    edited = _with(form, hint_low=False, cpu_temp_limit_c=100, meme_mode=False, hint_vsync=False)
    new = settings_from_form(edited, current)
    assert new.hint_low is False
    assert new.hint_vsync is False
    assert new.hint_fullscreen is True
    assert new.cpu_temp_limit_c == 100
    assert new.meme_mode is False
    assert new.playtime_minutes == 30
    assert new.autostart is True
    assert new.profiles == current.profiles
    assert new.overlay_visible is False


def test_hint_bounds_come_from_the_model() -> None:
    assert int_bounds("gpu_temp_limit_c") == (50, 110)
    assert int_bounds("cpu_temp_limit_c") == (50, 110)
    assert int_bounds("playtime_minutes") == (15, 720)


def test_fields_not_in_the_form_come_from_current() -> None:
    current = Settings(overlay_visible=False, click_through=False, refresh_hz=30)
    new = settings_from_form(form_from_settings(Settings()), current)
    assert (new.overlay_visible, new.click_through, new.refresh_hz) == (False, False, 30)


def test_out_of_range_values_are_rejected() -> None:
    current = Settings()
    form = _with(form_from_settings(current), opacity_percent=5)
    with pytest.raises(ValidationError):
        settings_from_form(form, current)


def test_hotkey_hints_list_all_keys_active_first() -> None:
    hints = hotkey_hints()
    assert len(hints) == len(HOTKEYS)
    assert hints[0] == ("Strg+Umschalt+F9", "Overlay ein/aus")
    assert ("Strg+Umschalt+F7", "Benchmark starten") in hints
    assert hints[-1] == ("Strg+Umschalt+F6", "Nächstes Lieblings-Theme")
    assert all("ab M5" not in description for _, description in hints)


def test_general_preview_replaces_only_edited_fields() -> None:
    from peeky.dialogs.settings_form import general_preview, restore_general

    loaded = Settings(layout=Layout.COMPACT, scale_percent=125, corner=Corner.TOP_LEFT)
    # The overlay shows a profile layout and a Ctrl+wheel scale.
    shown = loaded.model_copy(update={"layout": Layout.BENCHMARK, "scale_percent": 150})
    form = _with(form_from_settings(loaded), opacity_percent=50)
    preview, before = general_preview(shown, loaded, form, {})
    assert preview.opacity == 0.5
    assert preview.layout is Layout.BENCHMARK
    assert preview.scale_percent == 150
    assert before == {"opacity": shown.opacity}
    assert restore_general(preview, before) == shown


def test_general_preview_edit_back_restores_the_shown_value() -> None:
    from peeky.dialogs.settings_form import general_preview, restore_general

    loaded = Settings(
        layout=Layout.COMPACT, corner=Corner.TOP_LEFT, free_position=FreePosition(x=0.1, y=0.2)
    )
    shown = loaded.model_copy(update={"layout": Layout.BENCHMARK})
    edited = _with(
        form_from_settings(loaded),
        layout=Layout.STANDARD,
        corner=Corner.BOTTOM_RIGHT,
        metrics={"vram": False},
        scale_percent=175,
    )
    preview, before = general_preview(shown, loaded, edited, {})
    assert preview.layout is Layout.STANDARD
    assert preview.corner is Corner.BOTTOM_RIGHT
    assert preview.free_position is None
    assert preview.metrics.vram is False
    assert preview.scale_percent == 175
    # The overlay now shows the preview; the form goes back to the loaded values.
    back, before = general_preview(preview, loaded, form_from_settings(loaded), before)
    assert back.layout is Layout.BENCHMARK
    assert back.free_position == loaded.free_position
    assert back == shown
    assert restore_general(preview, before) == shown
