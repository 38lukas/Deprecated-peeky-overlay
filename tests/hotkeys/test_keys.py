from peeky.hotkeys.keys import (
    ACTIVE_HOTKEYS,
    HOTKEYS,
    MOD_ALT,
    MOD_CONTROL,
    MOD_NOREPEAT,
    MOD_SHIFT,
    HotkeyAction,
    hotkey_by_id,
    key_label,
)


def by_action(action: HotkeyAction):
    return next(h for h in HOTKEYS if h.action == action)


def test_all_hotkeys_use_ctrl_shift_without_repeat() -> None:
    for hotkey in HOTKEYS:
        assert hotkey.modifiers == MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT
        assert not hotkey.modifiers & MOD_ALT


def test_function_keys_f7_to_f11_and_settings_on_f8_not_f12() -> None:
    assert by_action(HotkeyAction.BENCHMARK).vk == 0x76  # F7
    assert by_action(HotkeyAction.OPEN_SETTINGS).vk == 0x77  # F8
    assert by_action(HotkeyAction.TOGGLE_OVERLAY).vk == 0x78  # F9
    assert by_action(HotkeyAction.TOGGLE_CLICK_THROUGH).vk == 0x79  # F10
    assert by_action(HotkeyAction.RECORD).vk == 0x7A  # F11
    assert all(h.vk != 0x7B for h in HOTKEYS)  # F12 is the debugger key


def test_next_theme_sits_on_f6_and_keeps_older_ids() -> None:
    next_theme = by_action(HotkeyAction.NEXT_THEME)
    assert next_theme.vk == 0x75  # F6
    assert next_theme.label == "Strg+Umschalt+F6"
    assert next_theme.active is True
    assert next_theme.id == len(HOTKEYS)  # appended: the ids of F7..F11 did not move
    assert by_action(HotkeyAction.TOGGLE_OVERLAY).id == 1


def test_labels_are_german() -> None:
    assert by_action(HotkeyAction.TOGGLE_OVERLAY).label == "Strg+Umschalt+F9"
    assert by_action(HotkeyAction.OPEN_SETTINGS).label == "Strg+Umschalt+F8"
    assert key_label(MOD_ALT, 0x41) == "Alt+A"


def test_record_and_benchmark_are_active() -> None:
    assert {h.action for h in ACTIVE_HOTKEYS} == {
        HotkeyAction.TOGGLE_OVERLAY,
        HotkeyAction.TOGGLE_CLICK_THROUGH,
        HotkeyAction.OPEN_SETTINGS,
        HotkeyAction.RECORD,
        HotkeyAction.BENCHMARK,
        HotkeyAction.NEXT_THEME,
    }
    record = by_action(HotkeyAction.RECORD)
    benchmark = by_action(HotkeyAction.BENCHMARK)
    assert record.active is True
    assert record.description == "Aufnahme starten/stoppen"
    assert benchmark.active is True
    assert benchmark.description == "Benchmark starten"


def test_ids_are_unique_and_map_back() -> None:
    ids = [h.id for h in HOTKEYS]
    assert len(set(ids)) == len(ids)
    assert all(0 < i < 0xC000 for i in ids)
    for hotkey in HOTKEYS:
        assert hotkey_by_id(hotkey.id) is hotkey
    assert hotkey_by_id(0) is None
    assert hotkey_by_id(999) is None
