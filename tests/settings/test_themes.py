import json
from pathlib import Path

import pytest

from peeky.settings import (
    BUILTIN_THEME_NAMES,
    BackgroundShape,
    FontWeight,
    OverlayStyle,
    TextEffect,
    ThemeError,
    builtin_theme,
    builtin_themes,
    export_theme,
    find_theme,
    font_warning,
    import_theme,
    list_user_themes,
    next_favorite,
    sanitize_theme_filename,
    save_user_theme,
    theme_display_name,
    theme_file,
    themes_dir,
    user_theme_path,
)

_NOT_A_LOOK = {
    "position",
    "free_position",
    "hotkey",
    "hotkeys",
    "process",
    "pinned_process",
    "opacity",
    "scale",
    "scale_percent",
}


def test_builtin_themes_are_valid() -> None:
    assert BUILTIN_THEME_NAMES == (
        "Peeky",
        "Minimal",
        "Hell",
        "Hoher Kontrast",
        "Farbenblind",
        "Terminal",
        "Neon",
    )
    assert builtin_theme("Peeky") == OverlayStyle()
    pairs = builtin_themes()
    assert tuple(name for name, _style in pairs) == BUILTIN_THEME_NAMES
    for name, style in pairs:
        assert isinstance(style, OverlayStyle)
        assert builtin_theme(name) == style
    with pytest.raises(ThemeError):
        builtin_theme("does-not-exist")


def test_builtin_themes_match_their_look() -> None:
    assert builtin_theme("Minimal") == OverlayStyle(
        background="#00000000",
        background_shape=BackgroundShape.NONE,
        text="#FFFFFFFF",
        accent="#FFFFFFFF",
        label="#FFFFFFCC",
        text_effect=TextEffect.OUTLINE,
        effect="#000000FF",
        outline_px=2,
        border_px=0,
    )
    assert builtin_theme("Hell") == OverlayStyle(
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
    )
    assert builtin_theme("Hoher Kontrast") == OverlayStyle(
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
    )
    assert builtin_theme("Farbenblind") == OverlayStyle(
        good="#0072B2FF",
        warn="#E69F00FF",
        bad="#CC79A7FF",
    )
    assert builtin_theme("Terminal") == OverlayStyle(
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
    )
    assert builtin_theme("Neon") == OverlayStyle(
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
    )


def test_export_then_import_roundtrip(tmp_path: Path) -> None:
    style = builtin_theme("Hoher Kontrast")
    path = tmp_path / "nested" / "theme.json"
    export_theme(path, "Hoher Kontrast", style)
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    assert "\r" not in text
    data = json.loads(text)
    assert list(data) == ["peeky_theme", "name", "style"]
    assert data["name"] == "Hoher Kontrast"
    assert _NOT_A_LOOK.isdisjoint(data)
    assert _NOT_A_LOOK.isdisjoint(data["style"])
    name, loaded, repairs = import_theme(path)
    assert name == "Hoher Kontrast"
    assert loaded == style
    assert repairs == []


@pytest.mark.parametrize(
    "payload",
    [
        "not json",
        '{"peeky_theme": 2}',
        "{}",
        "[]",
        '{"peeky_theme": 1}',
        '{"peeky_theme": 1, "style": []}',
        '{"peeky_theme": true, "style": {}}',
    ],
)
def test_broken_theme_file_raises(tmp_path: Path, payload: str) -> None:
    path = tmp_path / "broken.json"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(ThemeError):
        import_theme(path)


def test_import_repairs_one_invalid_color(tmp_path: Path) -> None:
    path = tmp_path / "Nacht.json"
    path.write_text(
        json.dumps(
            {
                "peeky_theme": 1,
                "name": "Nacht",
                "style": {"background": "nope", "text": "#112233", "nope": True},
            }
        ),
        encoding="utf-8",
    )
    name, style, repairs = import_theme(path)
    assert name == "Nacht"
    assert style == OverlayStyle(text="#112233")
    assert {item.split(":", 1)[0] for item in repairs} == {"background"}


def test_import_uses_stem_when_name_is_empty(tmp_path: Path) -> None:
    path = tmp_path / "Aus Datei.json"
    path.write_text(
        json.dumps({"peeky_theme": 1, "name": "", "style": {"text": "#AABBCC"}}),
        encoding="utf-8",
    )
    name, style, repairs = import_theme(path)
    assert name == "Aus Datei"
    assert style.text == "#AABBCCFF"
    assert repairs == []


def test_font_warning_names_the_missing_family() -> None:
    assert font_warning("Consolas", ["Segoe UI"]) == (
        "Schrift „Consolas“ ist nicht installiert. Peeky nutzt Segoe UI."
    )
    assert font_warning("segoe ui", ["Segoe UI"]) is None


def test_save_user_theme_numbers_a_collision(tmp_path: Path) -> None:
    style = builtin_theme("Neon")
    first, first_name = save_user_theme(tmp_path, "Mein", style)
    second, second_name = save_user_theme(tmp_path, "Mein", style)
    assert (first.name, first_name) == ("Mein.json", "Mein")
    assert (second.name, second_name) == ("Mein (2).json", "Mein (2)")
    # The name in the file matches the file name, so lookups find the second theme.
    assert import_theme(first)[0] == "Mein"
    assert import_theme(second)[0] == "Mein (2)"
    assert import_theme(second)[1] == style
    assert find_theme("Mein (2)", list_user_themes(tmp_path)) == style


def test_save_user_theme_never_takes_a_builtin_name(tmp_path: Path) -> None:
    style = OverlayStyle(text="#FF0000FF")
    path, name = save_user_theme(tmp_path, "Minimal", style)
    assert (path.name, name) == ("Minimal (2).json", "Minimal (2)")
    # Overwrite is refused for a built-in name too.
    path, name = save_user_theme(tmp_path, "minimal", style, overwrite=True)
    assert name == "minimal (3)"
    assert find_theme("Minimal") == builtin_theme("Minimal")
    assert find_theme("Minimal (2)", list_user_themes(tmp_path)) == style


def test_save_user_theme_overwrite_replaces_the_file_of_that_name(tmp_path: Path) -> None:
    old, _ = save_user_theme(tmp_path, "Mein", builtin_theme("Neon"))
    path, name = save_user_theme(tmp_path, "Mein", builtin_theme("Hell"), overwrite=True)
    assert (path, name) == (old, "Mein")
    assert list_user_themes(tmp_path) == (("Mein", builtin_theme("Hell")),)
    assert user_theme_path(tmp_path, "mein") == old
    assert user_theme_path(tmp_path, "Fehlt") is None


def test_save_user_theme_skips_a_taken_file_stem(tmp_path: Path) -> None:
    save_user_theme(tmp_path, "AB", builtin_theme("Neon"))
    path, name = save_user_theme(tmp_path, "A/B", builtin_theme("Hell"))
    assert (path.name, name) == ("AB (2).json", "A/B (2)")


def test_sanitize_theme_filename(tmp_path: Path) -> None:
    assert sanitize_theme_filename('  <Hell>:"/\\|?*  ') == "Hell"
    assert sanitize_theme_filename("Name.\n") == "Name"
    assert sanitize_theme_filename("a\x00b") == "ab"
    assert sanitize_theme_filename(" . ") == "Theme"
    assert sanitize_theme_filename("") == "Theme"
    assert theme_file(tmp_path, "A/B").name == "AB.json"


def test_list_user_themes_sorts_and_skips_broken(tmp_path: Path) -> None:
    save_user_theme(tmp_path, "Zeta", builtin_theme("Neon"))
    save_user_theme(tmp_path, "Alpha", builtin_theme("Hell"))
    (tmp_path / "broken.json").write_text("not json", encoding="utf-8")
    names = tuple(name for name, _style in list_user_themes(tmp_path))
    assert names == ("Alpha", "Zeta")
    assert list_user_themes(tmp_path / "missing") == ()


def test_themes_dir_is_under_app_data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("peeky.settings.theme_store.app_data_dir", lambda: tmp_path)
    assert themes_dir() == tmp_path / "themes"
    assert (tmp_path / "themes").is_dir()


def test_next_favorite_wraps_and_skips_unavailable() -> None:
    favorites = ("Peeky", "Weg", "Minimal")
    available = ("Peeky", "Minimal", "Hell")
    assert next_favorite("Minimal", ("Peeky", "Minimal"), available) == "Peeky"
    assert next_favorite("Peeky", favorites, available) == "Minimal"
    assert next_favorite("Hell", favorites, available) == "Peeky"
    assert next_favorite("Peeky", ("Weg",), available) is None


def test_theme_display_name_marks_a_changed_look() -> None:
    minimal = builtin_theme("Minimal")
    changed = minimal.model_copy(update={"text": "#FF00FFFF"})
    before = changed.model_dump()
    assert theme_display_name("Minimal", changed, minimal) == "Minimal (geändert)"
    assert theme_display_name("Minimal", minimal, minimal) == "Minimal"
    assert theme_display_name("Minimal (geändert)", changed, minimal) == "Minimal (geändert)"
    assert theme_display_name("Minimal (geändert)", minimal, minimal) == "Minimal"
    assert theme_display_name("Weg", changed, None) == "Weg (geändert)"
    assert changed.model_dump() == before
