"""Global hotkeys via RegisterHotKey, no keyboard hooks (M4.2).

- ``keys``: the hotkey table (Ctrl+Shift + F6..F11) with German labels, pure
- ``manager``: ``HotkeyManager`` (register, unregister, WM_HOTKEY -> action) and the
  hidden ``HotkeyWindow`` that receives WM_HOTKEY
"""

from peeky.hotkeys.keys import ACTIVE_HOTKEYS, HOTKEYS, Hotkey, HotkeyAction, key_label
from peeky.hotkeys.manager import HotkeyManager, HotkeyWindow, hotkey_id_from_message

__all__ = [
    "ACTIVE_HOTKEYS",
    "HOTKEYS",
    "Hotkey",
    "HotkeyAction",
    "HotkeyManager",
    "HotkeyWindow",
    "hotkey_id_from_message",
    "key_label",
]
