import dataclasses

import pytest

from peeky.metrics import SensorSnapshot


def test_empty_snapshot_has_only_none() -> None:
    snapshot = SensorSnapshot()
    assert all(getattr(snapshot, f.name) is None for f in dataclasses.fields(snapshot))


def test_snapshot_is_frozen() -> None:
    snapshot = SensorSnapshot(cpu_load_percent=12.5)
    with pytest.raises(dataclasses.FrozenInstanceError):
        snapshot.cpu_load_percent = 50.0  # type: ignore[misc]


def test_snapshot_keeps_values_and_missing_stays_none() -> None:
    snapshot = SensorSnapshot(
        gpu_name="AMD Radeon 780M Graphics", gpu_load_percent=6.0, timestamp=1.0
    )
    assert snapshot.gpu_name == "AMD Radeon 780M Graphics"
    assert snapshot.gpu_load_percent == 6.0
    assert snapshot.cpu_temp_c is None


def test_replace_creates_new_snapshot() -> None:
    old = SensorSnapshot(ram_used_gb=8.0)
    new = dataclasses.replace(old, ram_used_gb=9.0)
    assert old.ram_used_gb == 8.0
    assert new.ram_used_gb == 9.0
