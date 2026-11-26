"""Parser tests (M2.3 / M2.4). PresentMon is not started."""

import pytest

from peeky.capture import CsvLayout, HeaderError, PresentRow
from peeky.metrics import FrameSample

# Real header of PresentMon 2.4.1, logged on the first admin run (2026-11-26).
# Time comes in milliseconds (CPUStartTimeInMs); there is no MsPCLatency by default.
HEADER_V2 = (
    "Application,ProcessID,SwapChainAddress,PresentRuntime,SyncInterval,PresentFlags,"
    "AllowsTearing,PresentMode,TimeInMs,MsBetweenSimulationStart,MsBetweenPresents,"
    "MsBetweenDisplayChange,MsInPresentAPI,MsRenderPresentLatency,MsUntilDisplayed,"
    "CPUStartTimeInMs,MsBetweenAppStart,MsCPUBusy,MsCPUWait,MsGPULatency,MsGPUTime,MsGPUBusy,"
    "MsGPUWait,MsAnimationError,AnimationTime,MsFlipDelay,MsAllInputToPhotonLatency,"
    "MsClickToPhotonLatency"
)
LINE_V2 = (
    "Game.exe,4242,0x000001F2A3B4C5D0,DXGI,0,0,1,Hardware: Independent Flip,12345.678,NA,"
    "16.6667,16.6701,0.21,5.4,22.1,12345.678,16.6,10.2,6.4,1.1,14.9,14.8,1.8,NA,NA,NA,NA,NA"
)

# Same frame, older layout with the alias "FrameTime" and other column order.
HEADER_ALIAS = "ProcessID,Application,TimeInSeconds,SwapChainAddress,FrameTime"
LINE_ALIAS = "4242,Game.exe,12.345678,0x000001F2A3B4C5D0,16.6667"


def test_current_format_parses_all_fields() -> None:
    row = CsvLayout.from_header(HEADER_V2).parse(LINE_V2)
    assert row is not None
    assert row.frame.timestamp_s == pytest.approx(12.345678)  # CPUStartTimeInMs / 1000
    assert row == PresentRow(
        application="Game.exe",
        process_id=4242,
        swap_chain="0x000001F2A3B4C5D0",
        frame=FrameSample(
            timestamp_s=row.frame.timestamp_s,
            frametime_ms=16.6667,
            gpu_busy_ms=14.8,
            sync_interval=0,
            present_mode="Hardware: Independent Flip",
            pc_latency_ms=None,  # no MsPCLatency column in the real header
        ),
    )


def test_alias_frametime_gives_same_frametime() -> None:
    current = CsvLayout.from_header(HEADER_V2).parse(LINE_V2)
    alias = CsvLayout.from_header(HEADER_ALIAS).parse(LINE_ALIAS)
    assert current is not None and alias is not None
    assert alias.frame.frametime_ms == current.frame.frametime_ms
    assert alias.frame.timestamp_s == pytest.approx(current.frame.timestamp_s)
    assert alias.process_id == current.process_id


def test_missing_optional_columns_are_none() -> None:
    row = CsvLayout.from_header(HEADER_ALIAS).parse(LINE_ALIAS)
    assert row is not None
    assert row.frame.gpu_busy_ms is None
    assert row.frame.sync_interval is None
    assert row.frame.present_mode is None
    assert row.frame.pc_latency_ms is None


def test_na_frametime_gives_nothing() -> None:
    layout = CsvLayout.from_header(HEADER_ALIAS)
    assert layout.parse("4242,Game.exe,12.3,0x1,NA") is None


@pytest.mark.parametrize("frametime", ["0", "0.0", "-3.5", "nan", "inf", "abc"])
def test_unusable_frametime_gives_nothing(frametime: str) -> None:
    layout = CsvLayout.from_header(HEADER_ALIAS)
    assert layout.parse(f"4242,Game.exe,12.3,0x1,{frametime}") is None


def test_lowercase_alias_and_v1_names() -> None:
    layout = CsvLayout.from_header(
        "Application,ProcessID,SwapChainAddress,TimeInSeconds,msBetweenPresents,GPUBusy,PCLatency"
    )
    row = layout.parse("Game.exe,1,0x1,2.0,8.0,7.5,30.0")
    assert row is not None
    assert row.frame.frametime_ms == 8.0
    assert row.frame.gpu_busy_ms == 7.5
    assert row.frame.pc_latency_ms == 30.0


def test_time_in_milliseconds_is_converted() -> None:
    layout = CsvLayout.from_header("Application,ProcessID,SwapChainAddress,TimeInMs,FrameTime")
    row = layout.parse("Game.exe,1,0x1,2500,10.0")
    assert row is not None and row.frame.timestamp_s == pytest.approx(2.5)


def test_header_without_frametime_is_rejected() -> None:
    with pytest.raises(HeaderError, match="frametime"):
        CsvLayout.from_header("Application,ProcessID,SwapChainAddress,CPUStartTime")


def test_header_with_bom_and_crlf() -> None:
    layout = CsvLayout.from_header("﻿" + HEADER_ALIAS + "\r\n")
    assert layout.parse(LINE_ALIAS + "\r\n") is not None


def test_wrong_width_and_repeated_header_give_nothing() -> None:
    layout = CsvLayout.from_header(HEADER_ALIAS)
    assert layout.parse("4242,Game.exe,12.3") is None
    assert layout.parse(HEADER_ALIAS) is None
    assert layout.parse("") is None


def test_quoted_application_name_with_comma() -> None:
    layout = CsvLayout.from_header(HEADER_ALIAS)
    row = layout.parse('4242,"Hello, World.exe",12.3,0x1,10.0')
    assert row is not None and row.application == "Hello, World.exe"


def test_missing_process_id_gives_nothing() -> None:
    layout = CsvLayout.from_header(HEADER_ALIAS)
    assert layout.parse("NA,Game.exe,12.3,0x1,10.0") is None
