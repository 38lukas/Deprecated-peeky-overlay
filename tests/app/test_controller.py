from pathlib import Path

from loguru import logger

from peeky.app.controller import AppController
from peeky.hotkeys.keys import HotkeyAction
from peeky.settings import Corner, FreePosition, Layout, Settings, SettingsStore, load_settings


class FakeOverlay:
    def __init__(self) -> None:
        self.visible: list[bool] = []
        self.click_through: list[bool] = []
        self.applied: list[Settings] = []

    def setVisible(self, visible: bool) -> None:
        self.visible.append(visible)

    def set_click_through(self, enabled: bool) -> None:
        self.click_through.append(enabled)

    def apply_settings(self, settings: Settings) -> None:
        self.applied.append(settings)


class FakeCapture:
    def __init__(self) -> None:
        self.pinned: list[str | None] = []

    def set_pinned_name(self, name: str | None) -> None:
        self.pinned.append(name)


class FakeSensors:
    def __init__(self) -> None:
        self.intervals: list[float] = []

    def set_interval_s(self, interval_s: float) -> None:
        self.intervals.append(interval_s)


def make(tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.json")
    overlay, capture, sensors = FakeOverlay(), FakeCapture(), FakeSensors()
    quits: list[int] = []
    controller = AppController(
        store, overlay, capture=capture, sensors=sensors, quit_app=lambda: quits.append(1)
    )
    seen: list[Settings] = []
    controller.add_listener(seen.append)
    return controller, store, overlay, capture, sensors, quits, seen


def test_toggle_overlay_saves_and_hides_then_shows(tmp_path: Path) -> None:
    controller, store, overlay, _, _, _, seen = make(tmp_path)
    controller.toggle_overlay()
    assert overlay.visible == [False]
    assert load_settings(store.path).overlay_visible is False
    controller.toggle_overlay()
    assert overlay.visible == [False, True]
    assert store.settings.overlay_visible is True
    assert [s.overlay_visible for s in seen] == [False, True]  # tray follows


def test_toggle_click_through_saves_and_calls_overlay(tmp_path: Path) -> None:
    controller, store, overlay, _, _, _, seen = make(tmp_path)
    controller.toggle_click_through()
    assert overlay.click_through == [False]
    assert load_settings(store.path).click_through is False
    assert seen[-1].click_through is False


def test_drag_saves_free_position(tmp_path: Path) -> None:
    controller, store, _, _, _, _, _ = make(tmp_path)
    controller.on_position_dragged(FreePosition(x=0.5, y=0.25))
    assert load_settings(store.path).free_position == FreePosition(x=0.5, y=0.25)


def test_apply_saves_and_applies_and_reaches_capture_and_sensors(tmp_path: Path) -> None:
    controller, store, overlay, capture, sensors, _, seen = make(tmp_path)
    new = Settings(pinned_process="Game.exe", sensor_interval_ms=500, layout=Layout.COMPACT)
    controller.apply(new)
    assert load_settings(store.path) == new
    assert overlay.applied == [new]
    assert capture.pinned == ["Game.exe"]
    assert sensors.intervals == [0.5]
    assert seen == [new]


def test_apply_without_capture_relevant_change_leaves_capture_alone(tmp_path: Path) -> None:
    controller, _, overlay, capture, sensors, _, _ = make(tmp_path)
    controller.apply(Settings(corner=Corner.BOTTOM_RIGHT))
    assert len(overlay.applied) == 1
    assert capture.pinned == []
    assert sensors.intervals == []


def test_apply_unchanged_does_nothing(tmp_path: Path) -> None:
    controller, _, overlay, _, _, _, seen = make(tmp_path)
    controller.apply(Settings())
    assert overlay.applied == []
    assert seen == []


def test_quit_calls_quit(tmp_path: Path) -> None:
    controller, _, _, _, _, quits, _ = make(tmp_path)
    controller.quit()
    assert quits == [1]


def test_open_settings_logs_until_dialog_exists_then_calls_opener(tmp_path: Path) -> None:
    controller, *_ = make(tmp_path)
    messages: list[str] = []
    handler = logger.add(lambda m: messages.append(str(m)), level="INFO")
    try:
        controller.open_settings()
    finally:
        logger.remove(handler)
    assert any("Einstellungsdialog folgt" in m for m in messages)

    opened: list[int] = []
    controller.set_settings_opener(lambda: opened.append(1))
    controller.open_settings()
    assert opened == [1]


def test_hotkey_handlers_cover_m4_actions(tmp_path: Path) -> None:
    controller, _, overlay, _, _, _, _ = make(tmp_path)
    handlers = controller.hotkey_handlers()
    assert set(handlers) == {
        HotkeyAction.TOGGLE_OVERLAY,
        HotkeyAction.TOGGLE_CLICK_THROUGH,
        HotkeyAction.OPEN_SETTINGS,
    }
    handlers[HotkeyAction.TOGGLE_OVERLAY]()
    assert overlay.visible == [False]
