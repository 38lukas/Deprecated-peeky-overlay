from pathlib import Path

import pytest
from pydantic import ValidationError

from peeky.settings import (
    BACKGROUND_SHAPE_LABELS,
    COLOR_FIELDS,
    COLOR_TARGET_LABELS,
    FONT_WEIGHT_LABELS,
    FPS_PLACEMENT_LABELS,
    GRAPH_STYLE_LABELS,
    LABEL_STYLE_LABELS,
    METRIC_IDS,
    TEXT_EFFECT_LABELS,
    VALUE_ALIGN_LABELS,
    WIDTH_MODE_LABELS,
    BackgroundShape,
    ColorTarget,
    FontWeight,
    FpsPlacement,
    GraphStyle,
    LabelStyle,
    OverlayStyle,
    Settings,
    TextEffect,
    ValueAlign,
    WidthMode,
    color_to_hex,
    load_settings,
    normalize_metric_order,
    parse_color,
    save_settings,
    settings_from_data,
)


@pytest.mark.parametrize(
    ("text", "rgba", "stored"),
    [
        ("#ABC", (0xAA, 0xBB, 0xCC, 255), "#AABBCCFF"),
        ("#abc", (0xAA, 0xBB, 0xCC, 255), "#AABBCCFF"),
        ("#AABBCC", (0xAA, 0xBB, 0xCC, 255), "#AABBCCFF"),
        ("#aabbcc", (0xAA, 0xBB, 0xCC, 255), "#AABBCCFF"),
        ("#aAbBcC", (0xAA, 0xBB, 0xCC, 255), "#AABBCCFF"),
        ("#AABBCC80", (0xAA, 0xBB, 0xCC, 0x80), "#AABBCC80"),
        ("#aabbcc80", (0xAA, 0xBB, 0xCC, 0x80), "#AABBCC80"),
        ("#11223300", (0x11, 0x22, 0x33, 0), "#11223300"),
    ],
)
def test_parse_color_formats(text: str, rgba: tuple[int, int, int, int], stored: str) -> None:
    assert parse_color(text) == rgba
    assert color_to_hex(*rgba) == stored


@pytest.mark.parametrize("text", ["red", "#GG", "#12345", "", "#1234", "AABBCC", "#"])
def test_parse_color_rejects_nonsense(text: str) -> None:
    with pytest.raises(ValueError):
        parse_color(text)


def test_colors_are_stored_as_uppercase_with_alpha() -> None:
    style = OverlayStyle(background="#abc", text="#aabbcc", accent="#aAbBcCdD")
    assert style.background == "#AABBCCFF"
    assert style.text == "#AABBCCFF"
    assert style.accent == "#AABBCCDD"
    with pytest.raises(ValidationError):
        OverlayStyle(label="nope")


def test_invalid_style_fields_fall_back_alone() -> None:
    settings, problems = settings_from_data(
        {
            "theme_name": "Nacht",
            "style": {
                "background": "nope",
                "corner_radius_px": 99,
                "text": "#112233",
                "nope": True,
            },
        }
    )
    assert settings.style == OverlayStyle(text="#112233")
    assert settings.theme_name == "Nacht"
    assert {problem.split(":", 1)[0] for problem in problems} == {
        "style.background",
        "style.corner_radius_px",
    }


def test_missing_style_is_the_peeky_theme() -> None:
    settings, problems = settings_from_data({"opacity": 0.4})
    assert problems == []
    assert settings.style == OverlayStyle()
    assert settings.theme_name == "Peeky"
    assert settings.favorite_themes == ("Peeky", "Minimal")
    assert settings.opacity == 0.4


def test_broken_style_object_falls_back_as_a_whole() -> None:
    settings, problems = settings_from_data({"style": "nope", "opacity": 0.4})
    assert settings.style == OverlayStyle()
    assert settings.opacity == 0.4
    assert problems


def test_style_survives_save_and_load(tmp_path: Path) -> None:
    original = Settings(
        style=OverlayStyle(background="#11223344", corner_radius_px=4),
        theme_name="Nacht",
        favorite_themes=("Peeky", "Nacht"),
    )
    path = tmp_path / "settings.json"
    save_settings(original, path)
    assert load_settings(path) == original


def test_normalize_metric_order_drops_unknown_and_duplicates() -> None:
    assert normalize_metric_order(["gpu", "nope", "fps", "gpu", "fps"]) == (
        "gpu",
        "fps",
        "graph",
        "low_1",
        "low_01",
        "stutter",
        "bound",
        "pc_latency",
        "gpu_name",
        "cpu",
        "vram",
        "ram",
    )
    assert normalize_metric_order([]) == METRIC_IDS
    assert normalize_metric_order(("vram", None, "nope", "vram", "cpu")) == (
        "vram",
        "cpu",
        "fps",
        "graph",
        "low_1",
        "low_01",
        "stutter",
        "bound",
        "pc_latency",
        "gpu_name",
        "gpu",
        "ram",
    )


def test_metric_order_must_be_a_list() -> None:
    with pytest.raises(ValueError):
        normalize_metric_order("fps")
    settings, problems = settings_from_data({"style": {"metric_order": "fps", "width_px": 400}})
    assert settings.style.metric_order == METRIC_IDS
    assert settings.style.width_px == 400
    assert len(problems) == 1
    assert problems[0].startswith("style.metric_order")


def test_overlay_style_defaults_match_m4() -> None:
    style = OverlayStyle()
    assert style.background == "#14161CDC"
    assert parse_color(style.background) == (20, 22, 28, 220)
    assert style.border == "#00000000"
    assert style.text == "#F0F2F5FF"
    assert parse_color(style.text) == (240, 242, 245, 255)
    assert style.label == "#969CA8FF"
    assert parse_color(style.label) == (150, 156, 168, 255)
    assert style.accent == "#F0F2F5FF"
    assert style.good == "#78C8A0FF"
    assert parse_color(style.good) == (120, 200, 160, 255)
    assert style.warn == "#EBC85AFF"
    assert parse_color(style.warn) == (235, 200, 90, 255)
    assert style.bad == "#F05050FF"
    assert parse_color(style.bad) == (240, 80, 80, 255)
    assert style.graph_reference == "#C8CDD75A"
    assert parse_color(style.graph_reference) == (200, 205, 215, 90)
    assert style.graph_fill == "#FFFFFF0E"
    assert parse_color(style.graph_fill) == (255, 255, 255, 14)
    assert style.effect == "#000000FF"
    assert style.background_shape is BackgroundShape.TILE
    assert style.corner_radius_px == 10
    assert style.border_px == 0
    assert style.padding_x_px == 16
    assert style.padding_y_px == 12
    assert style.row_gap_px == 2
    assert style.section_gap_px == 8
    assert style.font_family == "Segoe UI"
    assert style.font_weight is FontWeight.DEMIBOLD
    assert style.process_pt == 10
    assert style.fps_pt == 26
    assert style.value_pt == 11
    assert style.label_pt == 11
    assert isinstance(style.process_pt, float)
    assert isinstance(style.fps_pt, float)
    assert style.text_effect is TextEffect.NONE
    assert style.outline_px == 1
    assert style.shadow_px == 1
    assert style.label_style is LabelStyle.LONG
    assert style.show_units is True
    assert style.value_align is ValueAlign.LEFT
    assert style.tabular_figures is True
    assert style.fps_bad == 30
    assert style.fps_warn == 60
    assert style.fps_bad_enabled is True
    assert style.fps_warn_enabled is True
    assert style.fps_relative_to_hz is False
    assert style.low_bad_ratio == 0.50
    assert style.low_warn_ratio == 0.75
    assert style.low_bad_enabled is True
    assert style.low_warn_enabled is True
    assert style.gpu_temp_warn_c == 80
    assert style.cpu_temp_warn_c == 85
    assert style.temp_warn_enabled is True
    assert style.temp_bad_enabled is True
    assert style.stutter_warn == 3
    assert style.stutter_bad == 10
    assert style.stutter_warn_enabled is True
    assert style.stutter_bad_enabled is True
    assert style.color_target is ColorTarget.VALUE
    assert style.width_mode is WidthMode.FIXED
    assert style.width_px == 280
    assert style.fps_placement is FpsPlacement.LARGE
    assert style.graph_height_px == 52
    assert style.graph_style is GraphStyle.LINE
    assert style.show_graph_reference is True
    assert style.show_stutter_marks is True
    assert style.metric_order == METRIC_IDS


def test_font_weight_applies_to_numbers_only() -> None:
    text = OverlayStyle.model_fields["font_weight"].description or ""
    assert "FPS" in text
    assert "process name" in text
    assert "regular" in text


def test_color_fields_are_the_eleven_roles() -> None:
    assert COLOR_FIELDS == (
        "background",
        "border",
        "text",
        "label",
        "accent",
        "good",
        "warn",
        "bad",
        "graph_reference",
        "graph_fill",
        "effect",
    )


def test_blank_font_family_is_segoe() -> None:
    assert OverlayStyle(font_family="  ").font_family == "Segoe UI"
    assert OverlayStyle(font_family=" Cascadia Mono ").font_family == "Cascadia Mono"


def test_blank_theme_name_and_favorites() -> None:
    assert Settings(theme_name="  ").theme_name == "Peeky"
    assert Settings(theme_name=" Minimal ").theme_name == "Minimal"
    assert Settings(favorite_themes=["", "  "]).favorite_themes == ("Peeky", "Minimal")
    assert Settings(favorite_themes=(" Peeky ", "Minimal")).favorite_themes == ("Peeky", "Minimal")
    settings, problems = settings_from_data({"favorite_themes": "Peeky", "theme_name": " "})
    assert settings.favorite_themes == ("Peeky", "Minimal")
    assert settings.theme_name == "Peeky"
    assert len(problems) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("corner_radius_px", -1),
        ("corner_radius_px", 25),
        ("border_px", 5),
        ("padding_x_px", 3),
        ("padding_y_px", 33),
        ("row_gap_px", 17),
        ("section_gap_px", 33),
        ("process_pt", 5),
        ("fps_pt", 97),
        ("value_pt", 73),
        ("label_pt", 5),
        ("outline_px", 0),
        ("shadow_px", 4),
        ("fps_bad", 0),
        ("fps_warn", 501),
        ("low_bad_ratio", 0.04),
        ("low_warn_ratio", 1.01),
        ("gpu_temp_warn_c", 39),
        ("cpu_temp_warn_c", 111),
        ("stutter_warn", 101),
        ("stutter_bad", 0),
        ("width_px", 119),
        ("width_px", 801),
        ("graph_height_px", 23),
        ("graph_height_px", 121),
        ("background_shape", "circle"),
        ("font_weight", "black"),
    ],
)
def test_style_rejects_out_of_range(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        OverlayStyle.model_validate({field: value})


def test_style_bounds_are_inclusive() -> None:
    low = OverlayStyle(
        corner_radius_px=0,
        border_px=0,
        padding_x_px=4,
        padding_y_px=4,
        row_gap_px=0,
        section_gap_px=0,
        process_pt=6,
        fps_pt=6,
        value_pt=6,
        label_pt=6,
        outline_px=1,
        shadow_px=1,
        fps_bad=1,
        fps_warn=1,
        low_bad_ratio=0.05,
        low_warn_ratio=0.05,
        gpu_temp_warn_c=40,
        cpu_temp_warn_c=40,
        stutter_warn=0,
        stutter_bad=1,
        width_px=120,
        graph_height_px=24,
    )
    high = OverlayStyle(
        corner_radius_px=24,
        border_px=4,
        padding_x_px=32,
        padding_y_px=32,
        row_gap_px=16,
        section_gap_px=32,
        process_pt=72,
        fps_pt=96,
        value_pt=72,
        label_pt=72,
        outline_px=4,
        shadow_px=3,
        fps_bad=240,
        fps_warn=500,
        low_bad_ratio=1,
        low_warn_ratio=1,
        gpu_temp_warn_c=110,
        cpu_temp_warn_c=110,
        stutter_warn=100,
        stutter_bad=200,
        width_px=800,
        graph_height_px=120,
    )
    assert low.corner_radius_px == 0
    assert low.fps_pt == 6
    assert high.fps_pt == 96
    assert high.process_pt == 72
    assert high.width_px == 800
    assert high.graph_height_px == 120


def test_labels_are_german() -> None:
    assert BACKGROUND_SHAPE_LABELS == {
        BackgroundShape.TILE: "Kachel",
        BackgroundShape.PER_ROW: "Je Zeile",
        BackgroundShape.NONE: "Keiner",
    }
    assert FONT_WEIGHT_LABELS == {
        FontWeight.NORMAL: "Normal",
        FontWeight.DEMIBOLD: "Halbfett",
        FontWeight.BOLD: "Fett",
    }
    assert TEXT_EFFECT_LABELS == {
        TextEffect.NONE: "Keiner",
        TextEffect.OUTLINE: "Kontur",
        TextEffect.SHADOW: "Schatten",
    }
    assert LABEL_STYLE_LABELS == {
        LabelStyle.LONG: "Lang",
        LabelStyle.SHORT: "Kurz",
        LabelStyle.NONE: "Keine",
    }
    assert VALUE_ALIGN_LABELS == {
        ValueAlign.LEFT: "Linksbündig",
        ValueAlign.RIGHT: "Rechtsbündig",
    }
    assert COLOR_TARGET_LABELS == {
        ColorTarget.VALUE: "Nur der Wert",
        ColorTarget.VALUE_AND_LABEL: "Wert und Beschriftung",
        ColorTarget.ROW_BACKGROUND: "Zeilenhintergrund",
    }
    assert GRAPH_STYLE_LABELS == {
        GraphStyle.LINE: "Linie",
        GraphStyle.BARS: "Balken",
        GraphStyle.FILLED: "Gefüllt",
    }
    assert WIDTH_MODE_LABELS == {
        WidthMode.AUTO: "Automatisch",
        WidthMode.FIXED: "Fest",
    }
    assert FPS_PLACEMENT_LABELS == {
        FpsPlacement.LARGE: "Groß oben",
        FpsPlacement.ROW: "Als normale Zeile",
    }
    assert set(BACKGROUND_SHAPE_LABELS) == set(BackgroundShape)
    assert set(FONT_WEIGHT_LABELS) == set(FontWeight)
    assert set(TEXT_EFFECT_LABELS) == set(TextEffect)
    assert set(LABEL_STYLE_LABELS) == set(LabelStyle)
    assert set(VALUE_ALIGN_LABELS) == set(ValueAlign)
    assert set(COLOR_TARGET_LABELS) == set(ColorTarget)
    assert set(GRAPH_STYLE_LABELS) == set(GraphStyle)
    assert set(WIDTH_MODE_LABELS) == set(WidthMode)
    assert set(FPS_PLACEMENT_LABELS) == set(FpsPlacement)


def test_style_is_immutable() -> None:
    with pytest.raises(ValidationError):
        OverlayStyle().corner_radius_px = 4  # type: ignore[misc]
