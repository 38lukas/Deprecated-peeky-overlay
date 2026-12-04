from pathlib import Path

from loguru import logger

from peeky.app.controller import AppController
from peeky.capture import CaptureStatus
from peeky.hotkeys.keys import HotkeyAction
from peeky.recording import SessionKind
from peeky.settings import (
    Corner,
    FreePosition,
    Layout,
    Settings,
    SettingsStore,
    load_settings,
)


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
        self.target_name: str | None = None
        self.target_hwnd: int | None = None

    def status(self) -> CaptureStatus:
        return CaptureStatus(self.target_name, None, target_hwnd=self.target_hwnd)


class FakeRecorder:
    def __init__(self) -> None:
        self.started: list[tuple[str, SessionKind]] = []
        self.stopped = 0
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def start_recording(self, process_name: str, kind: SessionKind) -> int:
        self.started.append((process_name, kind))
        self._active = True
        return 1

    def stop_recording(self) -> object:
        self.stopped += 1
        self._active = False
        return None


def make(tmp_path: Path, recorder: FakeRecorder | None = None):
    store = SettingsStore(tmp_path / "settings.json")
    overlay, capture = FakeOverlay(), FakeCapture()
    quits: list[int] = []
    controller = AppController(
        store,
        overlay,
        capture=capture,
        quit_app=lambda: quits.append(1),
        recorder=recorder,
    )
    seen: list[Settings] = []
    controller.add_listener(seen.append)
    return controller, store, overlay, capture, quits, seen


def test_toggle_overlay_saves_and_hides_then_shows(tmp_path: Path) -> None:
    controller, store, overlay, _, _, seen = make(tmp_path)
    controller.toggle_overlay()
    assert overlay.visible == [False]
    assert load_settings(store.path).overlay_visible is False
    controller.toggle_overlay()
    assert overlay.visible == [False, True]
    assert store.settings.overlay_visible is True
    assert [s.overlay_visible for s in seen] == [False, True]  # tray follows


def test_toggle_click_through_saves_and_calls_overlay(tmp_path: Path) -> None:
    controller, store, overlay, _, _, seen = make(tmp_path)
    controller.toggle_click_through()
    assert overlay.click_through == [False]
    assert load_settings(store.path).click_through is False
    assert seen[-1].click_through is False


def test_drag_saves_free_position(tmp_path: Path) -> None:
    controller, store, _, _, _, _ = make(tmp_path)
    controller.on_position_dragged(FreePosition(x=0.5, y=0.25))
    assert load_settings(store.path).free_position == FreePosition(x=0.5, y=0.25)


def test_apply_saves_and_applies(tmp_path: Path) -> None:
    controller, store, overlay, _, _, seen = make(tmp_path)
    new = Settings(corner=Corner.BOTTOM_RIGHT, layout=Layout.COMPACT)
    controller.apply(new)
    assert load_settings(store.path) == new
    assert overlay.applied == [new]
    assert seen == [new]


def test_apply_unchanged_does_nothing(tmp_path: Path) -> None:
    controller, _, overlay, _, _, seen = make(tmp_path)
    controller.apply(Settings())
    assert overlay.applied == []
    assert seen == []


def test_quit_calls_quit(tmp_path: Path) -> None:
    controller, _, _, _, quits, _ = make(tmp_path)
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


def test_open_sessions_calls_the_opener_and_does_not_raise_without_one(tmp_path: Path) -> None:
    controller, *_ = make(tmp_path)
    messages: list[str] = []
    handler = logger.add(lambda m: messages.append(str(m)), level="INFO")
    try:
        controller.open_sessions()
    finally:
        logger.remove(handler)
    assert any("Sessiondialog folgt" in message for message in messages)

    opened: list[int] = []
    controller.set_sessions_opener(lambda: opened.append(1))
    controller.open_sessions()
    assert opened == [1]


def test_hotkey_handlers_cover_record_and_m4_actions(tmp_path: Path) -> None:
    controller, _, overlay, _, _, _ = make(tmp_path)
    handlers = controller.hotkey_handlers()
    assert set(handlers) == {
        HotkeyAction.TOGGLE_OVERLAY,
        HotkeyAction.TOGGLE_CLICK_THROUGH,
        HotkeyAction.OPEN_SETTINGS,
        HotkeyAction.RECORD,
    }
    assert handlers[HotkeyAction.RECORD] == controller.toggle_recording
    handlers[HotkeyAction.TOGGLE_OVERLAY]()
    assert overlay.visible == [False]


def test_toggle_recording_starts_with_the_target_name_then_stops(tmp_path: Path) -> None:
    recorder = FakeRecorder()
    controller, _, _, capture, _, _ = make(tmp_path, recorder)
    capture.target_name = "Game.exe"
    controller.toggle_recording()
    assert recorder.started == [("Game.exe", SessionKind.RECORDING)]
    assert recorder.active is True
    controller.toggle_recording()
    assert recorder.stopped == 1
    assert recorder.active is False


def test_toggle_recording_without_a_target_uses_peeky(tmp_path: Path) -> None:
    recorder = FakeRecorder()
    controller, *_ = make(tmp_path, recorder)
    controller.toggle_recording()
    assert recorder.started == [("Peeky", SessionKind.RECORDING)]


def test_toggle_recording_without_recorder_does_not_raise(tmp_path: Path) -> None:
    controller, *_ = make(tmp_path)
    messages: list[str] = []
    handler = logger.add(lambda message: messages.append(str(message)), level="INFO")
    try:
        controller.toggle_recording()
    finally:
        logger.remove(handler)
    assert any("recorder" in message.lower() for message in messages)


def test_preview_shows_settings_without_saving(tmp_path: Path) -> None:
    controller, store, overlay, _, _, seen = make(tmp_path)
    shown = Settings(opacity=0.4)
    controller.preview(shown)
    assert overlay.applied == [shown]
    assert store.settings == Settings()
    assert not store.path.exists() or load_settings(store.path) == Settings()
    assert seen == []
    controller.preview(store.settings)
    assert overlay.applied[-1] == Settings()


def test_wheel_scale_is_saved_without_reapplying(tmp_path: Path) -> None:
    controller, store, overlay, _, _, seen = make(tmp_path)
    controller.on_scale_changed(125)
    assert load_settings(store.path).scale_percent == 125
    assert overlay.applied == []
    assert [s.scale_percent for s in seen] == [125]
    controller.on_scale_changed(125)
    assert len(seen) == 1


def test_toggles_and_drag_survive_a_later_preview(tmp_path: Path) -> None:
    controller, _, overlay, *_ = make(tmp_path)
    controller.toggle_overlay()
    controller.toggle_click_through()
    controller.on_position_dragged(FreePosition(x=0.3, y=0.7))
    controller.preview(controller.effective.model_copy(update={"opacity": 0.5}))
    shown = overlay.applied[-1]
    assert shown.overlay_visible is False
    assert shown.click_through is False
    assert shown.free_position == FreePosition(x=0.3, y=0.7)
