import csv

from peeky.recording import CSV_HEADER, FrameRow, SensorRow, export_session_csv


def _read(path) -> list[list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.reader(handle))


def _dicts(path) -> list[dict[str, str]]:
    header, *data = _read(path)
    assert tuple(header) == CSV_HEADER
    return [dict(zip(CSV_HEADER, row, strict=True)) for row in data]


def test_header_row_matches_and_bom_is_stripped(tmp_path) -> None:
    path = tmp_path / "session.csv"
    export_session_csv(path, [], [])
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    first = path.read_text(encoding="utf-8-sig").splitlines()[0]
    assert first == ",".join(CSV_HEADER)


def test_two_frames_and_one_sensor_write_three_data_rows(tmp_path) -> None:
    path = tmp_path / "session.csv"
    frames = [
        FrameRow(offset_ms=0, frametime_ms=16.7, gpu_busy_ms=10.0),
        FrameRow(offset_ms=20, frametime_ms=16.7, gpu_busy_ms=9.0),
    ]
    sensors = [SensorRow(offset_ms=10, gpu_temp_c=70.0, gpu_clock_mhz=1800.0)]
    assert export_session_csv(path, frames, sensors) == 3
    text = path.read_text(encoding="utf-8-sig")
    assert len(text.splitlines()) == 4
    raw = path.read_bytes()
    assert raw.count(b"\n") == 4
    assert b"\r\n" not in raw


def test_frame_and_sensor_fill_different_columns(tmp_path) -> None:
    path = tmp_path / "session.csv"
    export_session_csv(
        path,
        [FrameRow(offset_ms=0, frametime_ms=16.7, gpu_busy_ms=8.0)],
        [SensorRow(offset_ms=1000, gpu_temp_c=84.0, gpu_clock_mhz=1640.0, gpu_name="GPU")],
    )
    frame, sensor = _dicts(path)
    assert frame["art"] == "Bild"
    assert frame["frametime_ms"] == "16.7"
    assert frame["gpu_busy_ms"] == "8"
    assert frame["gpu_temp_c"] == ""
    assert sensor["art"] == "Sensor"
    assert sensor["frametime_ms"] == ""
    assert sensor["gpu_busy_ms"] == ""
    assert sensor["gpu_temp_c"] == "84"
    assert sensor["gpu_takt_mhz"] == "1640"


def test_none_is_empty_not_the_word_none_or_zero(tmp_path) -> None:
    path = tmp_path / "session.csv"
    export_session_csv(
        path,
        [FrameRow(offset_ms=5, frametime_ms=10.0, gpu_busy_ms=None)],
        [SensorRow(offset_ms=6)],
    )
    assert "None" not in path.read_text(encoding="utf-8-sig")
    frame, sensor = _dicts(path)
    assert frame["zeit_ms"] == "5"
    assert frame["frametime_ms"] == "10"
    for name in CSV_HEADER:
        if name not in {"art", "zeit_ms", "frametime_ms"}:
            assert frame[name] == ""
    assert sensor["zeit_ms"] == "6"
    for name in CSV_HEADER:
        if name not in {"art", "zeit_ms"}:
            assert sensor[name] == ""


def test_gpu_name_with_a_comma_stays_one_column(tmp_path) -> None:
    path = tmp_path / "session.csv"
    name = "AMD Radeon, 780M"
    count = export_session_csv(path, [], [SensorRow(offset_ms=0, gpu_name=name)])
    assert count == 1
    parsed = _read(path)
    assert len(parsed) == 2
    assert len(parsed[1]) == len(CSV_HEADER)
    assert parsed[1][CSV_HEADER.index("gpu_name")] == name


def test_frame_precedes_sensor_at_the_same_time(tmp_path) -> None:
    path = tmp_path / "session.csv"
    frames = [
        FrameRow(offset_ms=20, frametime_ms=15.0),
        FrameRow(offset_ms=0, frametime_ms=16.7),
    ]
    sensors = [
        SensorRow(offset_ms=0, gpu_temp_c=60.0),
        SensorRow(offset_ms=10, gpu_temp_c=61.0),
    ]
    export_session_csv(path, frames, sensors)
    rows = _dicts(path)
    assert [(row["art"], row["zeit_ms"]) for row in rows] == [
        ("Bild", "0"),
        ("Sensor", "0"),
        ("Sensor", "10"),
        ("Bild", "20"),
    ]
