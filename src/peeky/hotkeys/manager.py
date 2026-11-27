"""Registers the global hotkeys and turns WM_HOTKEY into actions (M4.2).

``RegisterHotKey`` only, no keyboard hook. The hotkeys are bound to a hidden native
helper window, not to the overlay: toggling click-through changes the overlay's window
flags, Qt then recreates its native window with a new HWND, and hotkeys bound to the old
handle would be lost. The helper window is never shown and never recreated. It is a real
window (not a thread message with ``hwnd=None``), so WM_HOTKEY also arrives while a
native modal loop runs, e.g. while a window is being moved.

A key another program already holds is logged by name; the other hotkeys still work.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
from collections.abc import Callable, Iterable, Mapping

from loguru import logger
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtWidgets import QWidget

from peeky.hotkeys.keys import ACTIVE_HOTKEYS, WM_HOTKEY, Hotkey, HotkeyAction, hotkey_by_id

RegisterFn = Callable[[int, int, int, int], None]  # (hwnd, id, modifiers, vk); raises on error
UnregisterFn = Callable[[int, int], None]  # (hwnd, id)


def _win32_register(hwnd: int, hotkey_id: int, modifiers: int, vk: int) -> None:
    import win32gui  # pywin32 only where Win32 is really used

    win32gui.RegisterHotKey(hwnd, hotkey_id, modifiers, vk)


def _win32_unregister(hwnd: int, hotkey_id: int) -> None:
    import win32gui

    win32gui.UnregisterHotKey(hwnd, hotkey_id)


def hotkey_id_from_message(event_type: bytes | QByteArray, message: object) -> int | None:
    """The hotkey id if ``message`` (address of a Win32 ``MSG``) is WM_HOTKEY, else None.

    PySide6 passes ``message`` as a shiboken ``VoidPtr``, which is falsy even when it
    points somewhere, so it is turned into an int before the null check.
    """
    if bytes(event_type) != b"windows_generic_MSG":
        return None
    address = int(message)
    if not address:
        return None
    msg = ctypes.wintypes.MSG.from_address(address)
    if msg.message != WM_HOTKEY:
        return None
    return int(msg.wParam)


class HotkeyWindow(QWidget):
    """Hidden native window that receives WM_HOTKEY. Never shown, so its HWND never changes."""

    def __init__(self, on_hotkey: Callable[[int], None]) -> None:
        super().__init__()
        self.setWindowTitle("Peeky hotkeys")
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self._on_hotkey = on_hotkey
        self.hwnd = int(self.winId())  # creates the native window without showing it

    def nativeEvent(self, event_type: QByteArray, message: int) -> tuple[bool, int]:
        hotkey_id = hotkey_id_from_message(event_type, message)
        if hotkey_id is None:
            return super().nativeEvent(event_type, message)
        self._on_hotkey(hotkey_id)
        return True, 0


class HotkeyManager:
    """Registers hotkeys on one window handle and calls the handler of a pressed hotkey.

    ``register``/``unregister`` replace Win32 in tests. Use from the Qt main thread.
    """

    def __init__(
        self,
        handlers: Mapping[HotkeyAction, Callable[[], None]],
        hotkeys: Iterable[Hotkey] = ACTIVE_HOTKEYS,
        register: RegisterFn = _win32_register,
        unregister: UnregisterFn = _win32_unregister,
    ) -> None:
        self._handlers = dict(handlers)
        self._hotkeys = tuple(hotkeys)
        self._register = register
        self._unregister = unregister
        self._hwnd: int | None = None
        self._registered: list[Hotkey] = []

    @property
    def registered(self) -> tuple[Hotkey, ...]:
        return tuple(self._registered)

    def start(self, hwnd: int) -> list[Hotkey]:
        """Register all hotkeys on ``hwnd``. Returns the ones that failed (already logged)."""
        self.stop()
        self._hwnd = hwnd
        failed: list[Hotkey] = []
        for hotkey in self._hotkeys:
            try:
                self._register(hwnd, hotkey.id, hotkey.modifiers, hotkey.vk)
            except Exception as exc:  # noqa: BLE001 - pywintypes.error; keep the rest
                failed.append(hotkey)
                logger.warning(
                    "Hotkey {} ({}) could not be registered, probably taken by another program: {}",
                    hotkey.label,
                    hotkey.description,
                    exc,
                )
            else:
                self._registered.append(hotkey)
        if self._registered:
            logger.info("Hotkeys registered: {}", ", ".join(h.label for h in self._registered))
        return failed

    def stop(self) -> None:
        """Unregister every registered hotkey. Safe to call twice."""
        if self._hwnd is not None:
            for hotkey in self._registered:
                try:
                    self._unregister(self._hwnd, hotkey.id)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Hotkey {} could not be unregistered: {}", hotkey.label, exc)
        self._registered.clear()
        self._hwnd = None

    def on_hotkey(self, hotkey_id: int) -> None:
        """Run the handler for a WM_HOTKEY id. Unknown ids and handler errors are logged."""
        hotkey = hotkey_by_id(hotkey_id)
        handler = self._handlers.get(hotkey.action) if hotkey else None
        if hotkey is None or handler is None:
            logger.warning("WM_HOTKEY with unknown id {}", hotkey_id)
            return
        logger.debug("Hotkey {} pressed", hotkey.label)
        try:
            handler()
        except Exception:  # noqa: BLE001 - a broken action must not end the Qt event loop
            logger.exception("Hotkey action {} failed", hotkey.action)
