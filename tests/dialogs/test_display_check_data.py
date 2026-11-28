from peeky.dialogs.display_check_data import (
    FULLSCREEN_ADVICE,
    VSYNC_ADVICE,
    CheckLevel,
    CheckRow,
    DisplayFacts,
    can_fix_borderless,
    check_rows,
    fix_advice,
    hz_text,
)
from peeky.metrics import DisplayStatus, VsyncReason, VsyncState


def rows(facts: DisplayFacts) -> dict[str, CheckRow]:
    return {row.label: row for row in check_rows(facts)}


def test_nothing_known_is_dashes_never_zero() -> None:
    shown = rows(DisplayFacts(DisplayStatus()))
    assert list(shown) == ["Spiel", "PresentMon", "Monitor", "Fenstermodus", "VSync", "FPS"]
    assert shown["Spiel"] == CheckRow("Spiel", "—", CheckLevel.UNKNOWN)
    assert shown["Monitor"] == CheckRow("Monitor", "— · —", CheckLevel.UNKNOWN)
    assert shown["Fenstermodus"].text == "—"
    assert shown["VSync"] == CheckRow("VSync", "—", CheckLevel.UNKNOWN)
    assert shown["FPS"] == CheckRow("FPS", "—", CheckLevel.UNKNOWN)
    assert shown["PresentMon"].level is CheckLevel.OK


def test_hz_text() -> None:
    assert hz_text(144) == "144 Hz"
    assert hz_text(143.98) == "144 Hz"
    assert hz_text(59.94) == "59,9 Hz"
    assert hz_text(None) == "—"
    assert hz_text(0) == "—"
    assert hz_text(float("nan")) == "—"


def test_good_borderless_game() -> None:
    status = DisplayStatus(
        target="Game.exe",
        monitor=r"\\.\DISPLAY1",
        refresh_hz=144,
        fps=143.6,
        vsync=VsyncState(False, VsyncReason.NOT_DETECTED),
        present_mode="Hardware: Independent Flip",
        exclusive=False,
    )
    shown = rows(DisplayFacts(status, windowed=False))
    assert shown["Spiel"] == CheckRow("Spiel", "Game.exe", CheckLevel.OK)
    assert shown["Monitor"].text == r"\\.\DISPLAY1 · 144 Hz"
    assert shown["Fenstermodus"] == CheckRow(
        "Fenstermodus",
        "Randloses Fenster (Present-Modus: Hardware: Independent Flip)",
        CheckLevel.OK,
    )
    assert shown["VSync"] == CheckRow("VSync", "Aus", CheckLevel.OK)
    assert shown["FPS"].text == "144"
    assert all(row.level is CheckLevel.OK for row in shown.values())


def test_vsync_on_names_the_limit_and_the_reason() -> None:
    status = DisplayStatus(
        target="Game.exe", refresh_hz=60, vsync=VsyncState(True, VsyncReason.SYNC_INTERVAL)
    )
    row = rows(DisplayFacts(status))["VSync"]
    assert row.level is CheckLevel.WARN
    assert row.text == "An – FPS auf 60 Hz begrenzt (Sync-Intervall > 0)"
    unknown_hz = DisplayStatus(vsync=VsyncState(True, VsyncReason.FPS_AT_REFRESH))
    assert "auf die Hz begrenzt" in rows(DisplayFacts(unknown_hz))["VSync"].text
    no_data = DisplayStatus(vsync=VsyncState(False, VsyncReason.NO_DATA))
    assert rows(DisplayFacts(no_data))["VSync"].level is CheckLevel.UNKNOWN


def test_window_modes() -> None:
    status = DisplayStatus(target="Game.exe")
    framed = rows(DisplayFacts(status, windowed=True))["Fenstermodus"]
    assert framed.level is CheckLevel.WARN
    assert "Fenster mit Rahmen" in framed.text
    peeky = rows(DisplayFacts(status, borderless_by_peeky=True, auto_borderless=True))
    assert peeky["Fenstermodus"] == CheckRow(
        "Fenstermodus", "Randlos (durch Peeky, automatisch)", CheckLevel.OK
    )
    exclusive = DisplayStatus(present_mode="Hardware: Legacy Flip", exclusive=True)
    row = rows(DisplayFacts(exclusive, windowed=False))["Fenstermodus"]
    assert row.level is CheckLevel.WARN
    assert row.text.startswith("Exklusives Vollbild vermutet (Present-Modus: Hardware: Legacy")


def test_presentmon_lost() -> None:
    row = rows(DisplayFacts(DisplayStatus(presentmon_lost=True)))["PresentMon"]
    assert row == CheckRow("PresentMon", "Läuft nicht mehr – keine FPS", CheckLevel.WARN)


def test_fix_advice_and_what_borderless_can_fix() -> None:
    vsync = VsyncState(True, VsyncReason.SYNC_INTERVAL)
    both = DisplayFacts(DisplayStatus(exclusive=True, vsync=vsync), windowed=True)
    assert fix_advice(both) == [FULLSCREEN_ADVICE, VSYNC_ADVICE]
    assert not can_fix_borderless(both)  # exclusive fullscreen: only the advice
    assert fix_advice(DisplayFacts(DisplayStatus())) == []
    assert can_fix_borderless(DisplayFacts(DisplayStatus(), windowed=True))
    assert not can_fix_borderless(DisplayFacts(DisplayStatus(), windowed=False))
    assert not can_fix_borderless(
        DisplayFacts(DisplayStatus(), windowed=True, borderless_by_peeky=True)
    )
