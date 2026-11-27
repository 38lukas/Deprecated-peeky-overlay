import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from loguru import logger
from pydantic import ValidationError

from peeky.settings import (
    Corner,
    FreePosition,
    Layout,
    MetricToggles,
    Settings,
    SettingsStore,
    default_settings_path,
    load_settings,
    save_settings,
)


@pytest.fixture
def errors() -> Iterator[list[str]]:
    messages: list[str] = []
    handler = logger.add(messages.append, level="ERROR", format="{message}")
    yield messages
    logger.remove(handler)


def custom() -> Settings:
    return Settings(
        overlay_visible=False,
        click_through=False,
        corner=Corner.BOTTOM_RIGHT,
        offset_px=8,
        free_position=FreePosition(x=0.3, y=0.7),
        opacity=0.5,
        scale_percent=150,
        layout=Layout.BENCHMARK,
        metrics=MetricToggles(graph=False, vram=False),
        graph_frames=500,
        sensor_interval_ms=500,
        refresh_hz=30,
        pinned_process="Spiel.exe",
        meme_mode=True,
        hints_enabled=False,
        first_run_done=True,
    )


def test_default_path_is_in_appdata(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert default_settings_path() == tmp_path / "Peeky" / "settings.json"


def test_missing_file_gives_defaults(tmp_path: Path) -> None:
    assert load_settings(tmp_path / "settings.json") == Settings()


def test_broken_json_gives_defaults(tmp_path: Path, errors: list[str]) -> None:
    path = tmp_path / "settings.json"
    path.write_text('{"opacity": 0.5,', encoding="utf-8")
    assert load_settings(path) == Settings()
    assert any("not valid JSON" in m for m in errors)


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    save_settings(custom(), path)
    assert load_settings(path) == custom()


def test_saved_file_is_indented_utf8(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    save_settings(Settings(pinned_process="Spiel_ä.exe"), path)
    text = path.read_text(encoding="utf-8")
    assert '\n  "opacity": 0.85' in text
    assert "Spiel_ä.exe" in text
    assert json.loads(text)["layout"] == "standard"


def test_unknown_fields_are_ignored(tmp_path: Path, errors: list[str]) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"layout": "compact", "from_the_future": True}), encoding="utf-8")
    assert load_settings(path) == Settings(layout=Layout.COMPACT)
    assert errors == []


def test_invalid_value_falls_back_and_is_logged(tmp_path: Path, errors: list[str]) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"opacity": 5, "offset_px": 40}), encoding="utf-8")
    loaded = load_settings(path)
    assert loaded.opacity == 0.85
    assert loaded.offset_px == 40
    assert any("opacity" in m for m in errors)


def test_save_leaves_no_temp_file(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    save_settings(Settings(), path)
    save_settings(custom(), path)
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]


def test_failed_replace_keeps_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "settings.json"
    save_settings(Settings(), path)
    before = path.read_bytes()

    def broken_replace(src: object, dst: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("peeky.settings.store.os.replace", broken_replace)
    with pytest.raises(OSError):
        save_settings(custom(), path)
    assert path.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]


def test_failed_write_keeps_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "settings.json"
    save_settings(Settings(), path)
    before = path.read_bytes()

    def broken_fsync(fd: int) -> None:
        raise OSError("write failed")

    monkeypatch.setattr("peeky.settings.store.os.fsync", broken_fsync)
    with pytest.raises(OSError):
        save_settings(custom(), path)
    assert path.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]


def test_store_update_saves(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    assert store.settings == Settings()
    new = store.update(corner=Corner.TOP_RIGHT, free_position={"x": 0.1, "y": 0.2})
    assert new.corner is Corner.TOP_RIGHT
    assert new.free_position == FreePosition(x=0.1, y=0.2)
    assert load_settings(path) == new
    assert SettingsStore(path).settings == new


def test_store_rejects_invalid_and_unknown(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    with pytest.raises(ValidationError):
        store.update(opacity=5)
    with pytest.raises(ValueError, match="opacityy"):
        store.update(opacityy=0.5)
    assert store.settings == Settings()
    assert not (tmp_path / "settings.json").exists()


def test_store_keeps_change_when_save_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, errors: list[str]
) -> None:
    store = SettingsStore(tmp_path / "settings.json")

    def broken_replace(src: object, dst: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("peeky.settings.store.os.replace", broken_replace)
    assert store.update(meme_mode=True).meme_mode is True
    assert store.settings.meme_mode is True
    assert any("Cannot save" in m for m in errors)
