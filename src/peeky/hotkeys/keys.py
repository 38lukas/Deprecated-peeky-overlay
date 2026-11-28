"""The hotkey table (M4.2, M5.4, M8.6). Pure: no Win32, no Qt.

All hotkeys use Ctrl+Shift. Settings sit on F8, not F12: Windows reserves F12 for the
debugger. All six keys are active: F9 shows the overlay, F10 toggles click-through,
F11 starts and stops a recording, F8 opens settings, F7 starts a benchmark, F6 switches
to the next favorite theme. New keys go at the end so the ids of the others stay.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

# RegisterHotKey modifiers (winuser.h).
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000  # holding the key down fires once, not repeatedly

MODIFIERS = MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT

WM_HOTKEY = 0x0312

# Virtual-key codes F1..F24 are 0x70..0x87.
VK_F6 = 0x75
VK_F7 = 0x76
VK_F8 = 0x77
VK_F9 = 0x78
VK_F10 = 0x79
VK_F11 = 0x7A


class HotkeyAction(StrEnum):
    TOGGLE_OVERLAY = "toggle_overlay"
    TOGGLE_CLICK_THROUGH = "toggle_click_through"
    OPEN_SETTINGS = "open_settings"
    RECORD = "record"
    BENCHMARK = "benchmark"
    NEXT_THEME = "next_theme"


@dataclass(frozen=True, slots=True)
class Hotkey:
    action: HotkeyAction
    vk: int
    description: str  # German, for the settings dialog
    active: bool = True  # registered now; ``False`` = arrives with a later milestone
    modifiers: int = MODIFIERS

    @property
    def id(self) -> int:
        """Hotkey id for RegisterHotKey and WM_HOTKEY's wParam (1-based, below 0xC000)."""
        return HOTKEYS.index(self) + 1

    @property
    def label(self) -> str:
        """Key combination in German, e.g. ``"Strg+Umschalt+F9"``."""
        return key_label(self.modifiers, self.vk)


HOTKEYS: tuple[Hotkey, ...] = (
    Hotkey(HotkeyAction.TOGGLE_OVERLAY, VK_F9, "Overlay ein/aus"),
    Hotkey(HotkeyAction.TOGGLE_CLICK_THROUGH, VK_F10, "Klicks durchlassen ein/aus"),
    Hotkey(HotkeyAction.RECORD, VK_F11, "Aufnahme starten/stoppen"),
    Hotkey(HotkeyAction.OPEN_SETTINGS, VK_F8, "Einstellungen"),
    Hotkey(HotkeyAction.BENCHMARK, VK_F7, "Benchmark starten"),
    Hotkey(HotkeyAction.NEXT_THEME, VK_F6, "Nächstes Lieblings-Theme"),
)

ACTIVE_HOTKEYS: tuple[Hotkey, ...] = tuple(h for h in HOTKEYS if h.active)


def key_label(modifiers: int, vk: int) -> str:
    """German name of a key combination; ``MOD_NOREPEAT`` is no key and is not shown."""
    parts = []
    if modifiers & MOD_CONTROL:
        parts.append("Strg")
    if modifiers & MOD_SHIFT:
        parts.append("Umschalt")
    if modifiers & MOD_ALT:
        parts.append("Alt")
    parts.append(_vk_name(vk))
    return "+".join(parts)


def _vk_name(vk: int) -> str:
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x6F}"
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    return f"0x{vk:02X}"


def hotkey_by_id(hotkey_id: int) -> Hotkey | None:
    """The hotkey a WM_HOTKEY wParam belongs to, or ``None`` for unknown ids."""
    if 1 <= hotkey_id <= len(HOTKEYS):
        return HOTKEYS[hotkey_id - 1]
    return None
