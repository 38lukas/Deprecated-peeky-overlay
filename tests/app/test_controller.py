from collections.abc import Callable
from pathlib import Path

import pytest
from loguru import logger

from peeky.app.autostart import NEEDS_BUILT_EXE, CommandResult, create_arguments, delete_arguments
from peeky.app.controller import AppController
from peeky.capture import CaptureStatus
from peeky.hotkeys.keys import HotkeyAction
from peeky.recording import Phase, SessionKind
from peeky.settings import (
    Corner,
    FreePosition,
    GameProfile,
    Layout,
    OverlayStyle,
    Settings,
    SettingsStore,
    builtin_theme,
    load_settings,
)


class FakeOverlay:
    def __init__(self) -> None:
        self.visible: list[bool] = []
        self.click_through: list[bool] = []
        self.applied: list[Settings] = []
        self.flashes: list[tuple[str, float]] = []

    def setVisible(self, visible: bool) -> None:
        self.visible.append(visible)

    def set_click_through(self, enabled: bool) -> None:
        self.click_through.append(enabled)

    def apply_settings(self, settings: Settings) -> None:
        self.applied.append(settings)

    def flash_text(self, text: str, seconds: float = 1.5) -> None:
        self.flashes.append((text, seconds))


class FakeCapture:
    def __init__(self) -> None:
        self.pinned: list[str | None] = []
        self.target_name: str | None = None
        self.target_hwnd: int | None = None

    def set_pinned_name(self, name: str | None) -> None:
        self.pinned.append(name)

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


class FakeSessions:
    def frames(self, session_id: int) -> list[object]:
        return []

    def sensors(self, session_id: int) -> list[object]:
        return []


class FakeSensors:
    def __init__(self) -> None:
        self.intervals: list[float] = []

    def set_interval_s(self, interval_s: float) -> None:
        self.intervals.append(interval_s)


def make(
    tmp_path: Path,
    recorder: FakeRecorder | None = None,
    sessions: FakeSessions | None = None,
    clock: Callable[[], float] | None = None,
    *,
    executable: str | None = None,
    task_runner: Callable | None = None,
    user_themes: Callable | None = None,
):
    store = SettingsStore(tmp_path / "settings.json")
    overlay, capture, sensors = FakeOverlay(), FakeCapture(), FakeSensors()
    quits: list[int] = []
    controller = AppController(
        store,
        overlay,
        capture=capture,
        sensors=sensors,
        quit_app=lambda: quits.append(1),
        recorder=recorder,
        sessions=sessions,
        **{
            key: value
            for key, value in {
                "clock": clock,
                "executable": executable,
                "task_runner": task_runner,
                "user_themes": user_themes if user_themes is not None else (lambda: ()),
            }.items()
            if value is not None
        },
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


def test_hotkey_handlers_cover_record_benchmark_and_m4_actions(tmp_path: Path) -> None:
    controller, _, overlay, _, _, _, _ = make(tmp_path)
    handlers = controller.hotkey_handlers()
    assert set(handlers) == {
        HotkeyAction.TOGGLE_OVERLAY,
        HotkeyAction.TOGGLE_CLICK_THROUGH,
        HotkeyAction.OPEN_SETTINGS,
        HotkeyAction.RECORD,
        HotkeyAction.BENCHMARK,
        HotkeyAction.NEXT_THEME,
    }
    assert handlers[HotkeyAction.NEXT_THEME] == controller.next_theme
    assert handlers[HotkeyAction.BENCHMARK] == controller.start_benchmark
    handlers[HotkeyAction.TOGGLE_OVERLAY]()
    assert overlay.visible == [False]


def test_toggle_recording_starts_with_the_target_name_then_stops(tmp_path: Path) -> None:
    recorder = FakeRecorder()
    controller, _, _, capture, _, _, _ = make(tmp_path, recorder)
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


def test_benchmark_banner_follows_the_driver(tmp_path: Path) -> None:
    recorder = FakeRecorder()
    now = [10.0]
    controller, _, overlay, capture, _, _, _ = make(
        tmp_path, recorder, sessions=FakeSessions(), clock=lambda: now[0]
    )
    capture.target_name = "Game.exe"
    controller.start_benchmark()
    assert overlay.visible == []  # already shown; a start does not toggle it
    assert recorder.started == []

    countdown = controller.overlay_banner(10.0)
    assert countdown is not None
    assert countdown.phase is Phase.COUNTDOWN
    assert countdown.countdown == 3

    recording = controller.overlay_banner(13.0)
    assert recording is not None and recording.phase is Phase.RECORDING
    assert recorder.started == [("Game.exe", SessionKind.BENCHMARK)]
    assert recording.remaining_s == pytest.approx(60.0)

    again = controller.overlay_banner(13.5)
    assert again is not None and again.phase is Phase.RECORDING
    assert recorder.started == [("Game.exe", SessionKind.BENCHMARK)]

    summary = controller.overlay_banner(13.0 + 60.0)
    assert summary is not None and summary.phase is Phase.SUMMARY
    assert recorder.stopped == 1

    assert controller.overlay_banner(13.0 + 60.0 + 10.0) is None


def test_record_hotkey_does_nothing_during_a_benchmark(tmp_path: Path) -> None:
    recorder = FakeRecorder()
    now = [0.0]
    controller, *_ = make(tmp_path, recorder, sessions=FakeSessions(), clock=lambda: now[0])
    controller.start_benchmark()

    controller.toggle_recording()  # countdown: the recorder has not started yet
    assert recorder.started == []
    assert recorder.stopped == 0

    controller.overlay_banner(3.0)
    controller.toggle_recording()
    assert recorder.started == [("Peeky", SessionKind.BENCHMARK)]
    assert recorder.stopped == 0

    controller.overlay_banner(3.0 + 60.0)
    controller.toggle_recording()
    assert recorder.stopped == 1
    assert len(recorder.started) == 1


def test_benchmark_shows_a_hidden_overlay(tmp_path: Path) -> None:
    recorder = FakeRecorder()
    controller, store, overlay, *_ = make(tmp_path, recorder, sessions=FakeSessions())
    controller.toggle_overlay()
    controller.start_benchmark()
    assert overlay.visible == [False, True]
    assert store.settings.overlay_visible is True


def test_benchmark_ignored_during_a_manual_recording(tmp_path: Path) -> None:
    recorder = FakeRecorder()
    recorder._active = True
    controller, _, overlay, *_ = make(tmp_path, recorder, sessions=FakeSessions())
    controller.toggle_overlay()
    controller.start_benchmark()
    assert overlay.visible == [False]
    assert recorder.started == []
    assert controller.overlay_banner(5.0) is None


def test_profile_changes_the_overlay_and_leaves_the_store(tmp_path: Path) -> None:
    controller, store, overlay, *_ = make(tmp_path)
    store.update(
        free_position=FreePosition(x=0.4, y=0.6),
        profiles={
            "Game.exe": GameProfile(
                layout=Layout.COMPACT, corner=Corner.BOTTOM_RIGHT, hint_low=False
            )
        },
    )
    controller.on_target("game.EXE")
    assert store.settings.layout is Layout.STANDARD
    assert store.settings.free_position == FreePosition(x=0.4, y=0.6)
    shown = overlay.applied[-1]
    assert shown.layout is Layout.COMPACT
    assert shown.corner is Corner.BOTTOM_RIGHT
    assert shown.hint_low is False
    assert shown.free_position is None

    controller.on_target("other.exe")
    assert overlay.applied[-1].layout is Layout.STANDARD
    assert overlay.applied[-1].free_position == FreePosition(x=0.4, y=0.6)

    # OK writes the globals onto the overlay. The profile returns on the next switch.
    controller.on_target("Game.exe")
    controller.apply(store.settings.model_copy(update={"scale_percent": 130}))
    assert overlay.applied[-1].layout is Layout.STANDARD
    assert overlay.applied[-1].scale_percent == 130
    controller.on_target(None)
    controller.on_target("Game.exe")
    assert overlay.applied[-1].layout is Layout.COMPACT


def test_save_profile_uses_the_effective_values_and_does_nothing_without_a_target(
    tmp_path: Path,
) -> None:
    controller, store, overlay, *_ = make(tmp_path)
    messages: list[str] = []
    handler = logger.add(lambda message: messages.append(str(message)), level="INFO")
    try:
        assert controller.save_profile() is None
    finally:
        logger.remove(handler)
    assert store.settings.profiles == {}
    assert any("profile not saved" in message for message in messages)

    store.update(profiles={"Game.exe": GameProfile(layout=Layout.COMPACT)})
    controller.on_target("Game.exe")
    assert overlay.applied[-1].layout is Layout.COMPACT
    assert controller.save_profile() == "Game.exe"
    assert store.settings.layout is Layout.STANDARD
    assert store.settings.profiles["Game.exe"].layout is Layout.COMPACT
    assert len(overlay.applied) == 1  # saving does not push settings onto the overlay again


def test_autostart_runs_only_when_the_switch_changes(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def runner(args: list[str]) -> CommandResult:
        calls.append(args)
        return CommandResult(0)

    controller, store, *_ = make(
        tmp_path, executable=r"C:\Program Files\Peeky.exe", task_runner=runner
    )
    controller.apply(Settings(layout=Layout.COMPACT))
    assert calls == []
    assert store.settings.autostart is False

    message = controller.apply(store.settings.model_copy(update={"autostart": True}))
    assert message is None
    assert calls == [create_arguments(r"C:\Program Files\Peeky.exe")]
    assert store.settings.autostart is True

    controller.apply(store.settings.model_copy(update={"scale_percent": 140}))
    assert calls == [create_arguments(r"C:\Program Files\Peeky.exe")]  # switch did not change

    message = controller.apply(store.settings.model_copy(update={"autostart": False}))
    assert message is None
    assert calls[-1] == delete_arguments()
    assert store.settings.autostart is False


def test_autostart_from_python_is_not_saved(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    controller, store, *_ = make(
        tmp_path,
        executable=r"C:\Python\python.exe",
        task_runner=lambda args: calls.append(args) or CommandResult(0),
    )
    message = controller.apply(Settings(layout=Layout.BENCHMARK, autostart=True))
    assert message == NEEDS_BUILT_EXE
    assert calls == []
    assert store.settings.autostart is False
    assert store.settings.layout is Layout.BENCHMARK


def test_benchmark_without_a_recorder_logs_and_does_nothing(tmp_path: Path) -> None:
    controller, *_ = make(tmp_path)
    messages: list[str] = []
    handler = logger.add(lambda message: messages.append(str(message)), level="INFO")
    try:
        controller.start_benchmark()
    finally:
        logger.remove(handler)
    assert controller.overlay_banner(0.0) is None
    assert any("recorder" in message.lower() for message in messages)


def test_preview_shows_settings_without_saving(tmp_path: Path) -> None:
    controller, store, overlay, capture, sensors, _, seen = make(tmp_path)
    shown = Settings(opacity=0.4)
    controller.preview(shown)
    assert overlay.applied == [shown]
    assert store.settings == Settings()
    assert not store.path.exists() or load_settings(store.path) == Settings()
    assert seen == []
    assert capture.pinned == [] and sensors.intervals == []
    controller.preview(store.settings)
    assert overlay.applied[-1] == Settings()


def test_wheel_scale_is_saved_without_reapplying(tmp_path: Path) -> None:
    controller, store, overlay, _, _, _, seen = make(tmp_path)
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


MINE = OverlayStyle(text="#FF0000FF", background="#00000000")


def test_theme_hotkey_cycles_favorites_saves_and_flashes(tmp_path: Path) -> None:
    controller, store, overlay, _, _, _, seen = make(tmp_path)
    assert controller.next_theme() == "Minimal"
    assert store.settings.theme_name == "Minimal"
    assert store.settings.style == builtin_theme("Minimal")
    assert load_settings(tmp_path / "settings.json").style == builtin_theme("Minimal")
    assert overlay.applied[-1].style == builtin_theme("Minimal")
    assert overlay.flashes == [("Minimal", 1.5)]
    assert seen[-1].theme_name == "Minimal"

    assert controller.next_theme() == "Peeky"
    assert store.settings.style == OverlayStyle()
    assert overlay.flashes[-1] == ("Peeky", 1.5)


def test_theme_hotkey_skips_unknown_and_finds_user_themes(tmp_path: Path) -> None:
    controller, store, overlay, *_ = make(tmp_path, user_themes=lambda: (("Mein", MINE),))
    store.update(favorite_themes=("Peeky", "Gibt es nicht", "Mein"))
    assert controller.next_theme() == "Mein"
    assert store.settings.style == MINE
    assert controller.next_theme() == "Peeky"
    assert [name for name, _ in overlay.flashes] == ["Mein", "Peeky"]


def test_theme_hotkey_without_usable_favorite_does_nothing(tmp_path: Path) -> None:
    controller, store, overlay, *_ = make(tmp_path)
    store.update(favorite_themes=("Weg",))
    assert controller.next_theme() is None
    assert store.settings.theme_name == "Peeky"
    assert overlay.applied == []
    assert overlay.flashes == []


def test_theme_hotkey_keeps_the_profile_layout(tmp_path: Path) -> None:
    controller, store, overlay, *_ = make(tmp_path)
    store.update(profiles={"Game.exe": GameProfile(layout=Layout.COMPACT)})
    controller.on_target("Game.exe")
    controller.next_theme()
    shown = overlay.applied[-1]
    assert shown.layout is Layout.COMPACT
    assert shown.style == builtin_theme("Minimal")
    assert store.settings.layout is Layout.STANDARD


def test_profile_theme_is_laid_over_the_overlay_only(tmp_path: Path) -> None:
    controller, store, overlay, *_ = make(tmp_path, user_themes=lambda: (("Mein", MINE),))
    store.update(
        profiles={
            "Game.exe": GameProfile(theme="Hell"),
            "Other.exe": GameProfile(theme="Mein"),
            "Plain.exe": GameProfile(layout=Layout.COMPACT),
        }
    )
    controller.on_target("Game.exe")
    assert overlay.applied[-1].style == builtin_theme("Hell")
    assert overlay.applied[-1].theme_name == "Hell"
    assert store.settings.style == OverlayStyle()
    assert store.settings.theme_name == "Peeky"

    controller.on_target("Other.exe")
    assert overlay.applied[-1].style == MINE

    controller.on_target("Plain.exe")  # no theme: the general look
    assert overlay.applied[-1].style == OverlayStyle()
    controller.on_target(None)
    assert overlay.applied[-1].style == OverlayStyle()


def test_unknown_profile_theme_uses_the_general_look_and_logs_once(tmp_path: Path) -> None:
    controller, store, overlay, *_ = make(tmp_path)
    store.update(profiles={"Game.exe": GameProfile(theme="Verloren", layout=Layout.COMPACT)})
    messages: list[str] = []
    handler = logger.add(lambda message: messages.append(str(message)), level="WARNING")
    try:
        controller.on_target("Game.exe")
        controller.on_target(None)
        controller.on_target("Game.exe")
    finally:
        logger.remove(handler)
    assert overlay.applied[-1].style == OverlayStyle()
    assert overlay.applied[-1].layout is Layout.COMPACT
    assert sum("Verloren" in message for message in messages) == 1


def test_save_profile_stores_the_shown_theme_only_when_it_is_its_own(tmp_path: Path) -> None:
    controller, store, *_ = make(tmp_path)
    controller.on_target("Game.exe")
    controller.save_profile()
    assert store.settings.profiles["Game.exe"].theme is None  # general look

    store.update(profiles={"Game.exe": GameProfile(theme="Neon")})
    controller.on_target("Game.exe")
    controller.save_profile()
    assert store.settings.profiles["Game.exe"].theme == "Neon"

    edited = controller.effective.model_copy(
        update={"style": MINE, "theme_name": "Neon (geändert)"}
    )
    controller.preview(edited)
    controller.save_profile()
    assert store.settings.profiles["Game.exe"].theme is None


# --- M9.2 borderless, M7.3 "Randlos automatisch", M9.5 display check -----------------


class FakeBorderless:
    """Stands in for BorderlessWindow: records calls, never touches a window."""

    def __init__(self, hwnd: int, windowed: bool = True, works: bool = True) -> None:
        self.hwnd = hwnd
        self.windowed = windowed
        self.works = works
        self.applied = False
        self.calls: list[str] = []

    def can_apply(self) -> bool:
        return self.windowed and not self.applied

    def apply(self) -> bool:
        self.calls.append("apply")
        if not self.can_apply() or not self.works:
            return False
        self.applied = True
        return True

    def restore(self) -> bool:
        self.calls.append("restore")
        was = self.applied
        self.applied = False
        return was


def make_borderless(tmp_path: Path, windowed: bool = True, works: bool = True):
    store = SettingsStore(tmp_path / "settings.json")
    overlay, capture = FakeOverlay(), FakeCapture()
    windows: dict[int, FakeBorderless] = {}

    def factory(hwnd: int) -> FakeBorderless:
        windows[hwnd] = FakeBorderless(hwnd, windowed, works)
        return windows[hwnd]

    controller = AppController(
        store, overlay, capture=capture, user_themes=lambda: (), borderless_factory=factory
    )
    return controller, store, capture, windows


def test_make_borderless_and_restore_the_target_window(tmp_path: Path) -> None:
    from peeky.app.controller import (
        BORDERLESS_ALREADY,
        BORDERLESS_DONE,
        BORDERLESS_NO_WINDOW,
        RESTORE_DONE,
        RESTORE_NOTHING,
    )

    controller, _, capture, windows = make_borderless(tmp_path)
    assert controller.make_borderless() == BORDERLESS_NO_WINDOW
    assert controller.target_windowed() is None
    capture.target_name, capture.target_hwnd = "Game.exe", 0x42
    controller.on_target("Game.exe")
    assert controller.target_windowed() is True
    assert controller.make_borderless() == BORDERLESS_DONE
    assert controller.borderless_applied()
    assert controller.make_borderless() == BORDERLESS_ALREADY
    assert windows[0x42].calls == ["apply"]  # one object per handle, original kept
    assert controller.restore_window() == RESTORE_DONE
    assert not controller.borderless_applied()
    assert controller.restore_window() == RESTORE_NOTHING


def test_borderless_only_in_window_mode(tmp_path: Path) -> None:
    from peeky.app.controller import BORDERLESS_FAILED, BORDERLESS_NOT_WINDOWED

    controller, _, capture, windows = make_borderless(tmp_path, windowed=False)
    capture.target_hwnd = 0x42
    assert controller.make_borderless() == BORDERLESS_NOT_WINDOWED
    assert windows[0x42].calls == []
    controller, _, capture, _ = make_borderless(tmp_path, works=False)
    capture.target_hwnd = 0x43
    assert controller.make_borderless() == BORDERLESS_FAILED


def test_exclusive_fullscreen_gets_the_explanation_instead(tmp_path: Path) -> None:
    from peeky.app.controller import BORDERLESS_EXCLUSIVE
    from peeky.metrics import DisplayStatus

    controller, _, capture, windows = make_borderless(tmp_path)
    capture.target_hwnd = 0x42
    controller.set_display_source(lambda: DisplayStatus(target="Game.exe", exclusive=True))
    assert controller.make_borderless() == BORDERLESS_EXCLUSIVE
    assert windows[0x42].calls == []
    assert controller.display_status().exclusive is True


def test_target_change_keeps_the_window_and_quit_restores_all(tmp_path: Path) -> None:
    controller, _, capture, windows = make_borderless(tmp_path)
    capture.target_name, capture.target_hwnd = "A.exe", 0x1
    controller.make_borderless()
    capture.target_name, capture.target_hwnd = "B.exe", 0x2
    controller.on_target("B.exe")
    controller.make_borderless()
    assert windows[0x1].applied  # a target change does not undo the user's choice
    controller.restore_all()  # app.aboutToQuit
    assert not windows[0x1].applied
    assert not windows[0x2].applied


def test_auto_borderless_from_the_profile_on_target_and_window_change(tmp_path: Path) -> None:
    controller, store, capture, windows = make_borderless(tmp_path)
    store.update(profiles={"Game.exe": GameProfile(borderless_auto=True)})
    capture.target_name = "Game.exe"
    controller.on_target("Game.exe")  # window handle not known yet
    assert windows == {}
    capture.target_hwnd = 0x42
    controller.on_target_window(0x42)
    assert windows[0x42].applied
    controller.on_target_window(0x42)
    assert windows[0x42].calls == ["apply"]  # once per handle
    # Another game without the switch stays as it is.
    capture.target_name, capture.target_hwnd = "Other.exe", 0x43
    controller.on_target("Other.exe")
    controller.on_target_window(0x43)
    assert 0x43 not in windows


def test_auto_borderless_skips_a_window_that_is_not_windowed(tmp_path: Path) -> None:
    controller, store, capture, windows = make_borderless(tmp_path, windowed=False)
    store.update(profiles={"Game.exe": GameProfile(borderless_auto=True)})
    capture.target_name, capture.target_hwnd = "Game.exe", 0x42
    controller.on_target("Game.exe")
    controller.on_target_window(0x42)
    assert windows[0x42].calls == []


def test_set_auto_borderless_saves_the_profile_and_applies(tmp_path: Path) -> None:
    controller, store, capture, windows = make_borderless(tmp_path)
    assert controller.set_auto_borderless(True) is False  # no target, nothing saved
    assert store.settings.profiles == {}
    capture.target_name, capture.target_hwnd = "Game.exe", 0x42
    controller.on_target("Game.exe")
    assert controller.set_auto_borderless(True) is True
    assert load_settings(store.path).profiles["Game.exe"].borderless_auto is True
    assert controller.auto_borderless()
    assert windows[0x42].applied
    controller.set_auto_borderless(False)
    assert not controller.auto_borderless()
    assert windows[0x42].applied  # switching it off does not restore by itself


def test_open_display_check_calls_the_opener(tmp_path: Path) -> None:
    controller, *_ = make(tmp_path)
    controller.open_display_check()  # not wired: only logged
    opened: list[int] = []
    controller.set_display_check_opener(lambda: opened.append(1))
    controller.open_display_check()
    assert opened == [1]


def test_display_status_without_source_names_the_target(tmp_path: Path) -> None:
    controller, _, capture, _ = make_borderless(tmp_path)
    capture.target_name, capture.target_hwnd = "Game.exe", 0x42
    status = controller.display_status()
    assert (status.target, status.hwnd, status.refresh_hz) == ("Game.exe", 0x42, None)
