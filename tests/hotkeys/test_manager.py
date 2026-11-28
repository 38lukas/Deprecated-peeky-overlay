import ctypes
import ctypes.wintypes

import pytest
from loguru import logger

from peeky.hotkeys.keys import ACTIVE_HOTKEYS, WM_HOTKEY, HotkeyAction
from peeky.hotkeys.manager import HotkeyManager, hotkey_id_from_message


class FakeWin32:
    def __init__(self, busy_vks: set[int] = frozenset()) -> None:
        self.busy_vks = busy_vks
        self.registered: dict[int, tuple[int, int, int]] = {}
        self.unregistered: list[tuple[int, int]] = []

    def register(self, hwnd: int, hotkey_id: int, modifiers: int, vk: int) -> None:
        if vk in self.busy_vks:
            raise OSError(1409, "RegisterHotKey", "hotkey already registered")
        self.registered[hotkey_id] = (hwnd, modifiers, vk)

    def unregister(self, hwnd: int, hotkey_id: int) -> None:
        self.unregistered.append((hwnd, hotkey_id))


@pytest.fixture
def logs() -> list[str]:
    messages: list[str] = []
    handler = logger.add(lambda m: messages.append(str(m)), level="DEBUG")
    yield messages
    logger.remove(handler)


def make(win32: FakeWin32, calls: list[str]) -> HotkeyManager:
    handlers = {action: (lambda a=action: calls.append(a)) for action in HotkeyAction}
    return HotkeyManager(handlers, register=win32.register, unregister=win32.unregister)


def test_registers_all_active_hotkeys_on_the_handle() -> None:
    win32 = FakeWin32()
    manager = make(win32, [])
    assert manager.start(1234) == []
    assert set(win32.registered) == {h.id for h in ACTIVE_HOTKEYS}
    assert all(hwnd == 1234 for hwnd, _, _ in win32.registered.values())


def test_busy_key_is_logged_by_name_and_the_rest_still_registers(logs: list[str]) -> None:
    win32 = FakeWin32(busy_vks={0x78})  # F9 taken by another program
    manager = make(win32, [])
    failed = manager.start(1)
    assert [h.action for h in failed] == [HotkeyAction.TOGGLE_OVERLAY]
    assert {h.action for h in manager.registered} == {
        HotkeyAction.TOGGLE_CLICK_THROUGH,
        HotkeyAction.OPEN_SETTINGS,
        HotkeyAction.RECORD,
        HotkeyAction.BENCHMARK,
        HotkeyAction.NEXT_THEME,
    }
    assert any("Strg+Umschalt+F9" in m for m in logs)


def test_wm_hotkey_id_runs_the_right_action() -> None:
    calls: list[str] = []
    manager = make(FakeWin32(), calls)
    manager.start(1)
    for hotkey in ACTIVE_HOTKEYS:
        manager.on_hotkey(hotkey.id)
    assert calls == [h.action for h in ACTIVE_HOTKEYS]


def test_unknown_id_and_failing_handler_are_logged_not_raised(logs: list[str]) -> None:
    def boom() -> None:
        raise RuntimeError("broken")

    manager = HotkeyManager({HotkeyAction.TOGGLE_OVERLAY: boom}, register=FakeWin32().register)
    manager.on_hotkey(999)
    manager.on_hotkey(ACTIVE_HOTKEYS[0].id)
    assert any("unknown id 999" in m for m in logs)
    assert any("failed" in m for m in logs)


def test_stop_unregisters_only_registered_keys_once() -> None:
    win32 = FakeWin32(busy_vks={0x79})
    manager = make(win32, [])
    manager.start(55)
    manager.stop()
    manager.stop()
    assert sorted(win32.unregistered) == sorted((55, h.id) for h in manager_registered(win32))
    assert manager.registered == ()


def manager_registered(win32: FakeWin32):
    return [h for h in ACTIVE_HOTKEYS if h.id in win32.registered]


def make_msg(message: int, wparam: int) -> ctypes.wintypes.MSG:
    msg = ctypes.wintypes.MSG()
    msg.message = message
    msg.wParam = wparam
    return msg


def test_message_parsing_finds_wm_hotkey_only() -> None:
    hotkey = make_msg(WM_HOTKEY, 3)
    other = make_msg(0x0100, 3)  # WM_KEYDOWN
    assert hotkey_id_from_message(b"windows_generic_MSG", ctypes.addressof(hotkey)) == 3
    assert hotkey_id_from_message(b"windows_generic_MSG", ctypes.addressof(other)) is None
    assert hotkey_id_from_message(b"xcb_generic_event_t", ctypes.addressof(hotkey)) is None
    assert hotkey_id_from_message(b"windows_generic_MSG", 0) is None


def test_message_parsing_accepts_pyside_voidptr() -> None:
    # PySide6 hands nativeEvent a shiboken VoidPtr, which is falsy despite its address.
    from shiboken6 import VoidPtr

    hotkey = make_msg(WM_HOTKEY, 2)
    pointer = VoidPtr(ctypes.addressof(hotkey))
    assert hotkey_id_from_message(b"windows_generic_MSG", pointer) == 2
