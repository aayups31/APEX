import json
import struct

import pytest

from apexsim.data.f125_capture import (
    HEADER,
    LAP,
    STATUS,
    TELEMETRY,
    CaptureBudgetReached,
    CaptureWriter,
    decode,
    replay,
)


def packet(kind, size, *, session_time=10., frame=100, player=1):
    data = bytearray(size)
    HEADER.pack_into(data, 0, 2025, 25, 1, 0, 1, kind, 42, session_time, frame, frame, player, 255)
    return data


def test_f125_player_telemetry_uses_packed_sizes_and_official_wheel_order():
    assert (HEADER.size, TELEMETRY.size, STATUS.size, LAP.size) == (29, 60, 55, 57)
    raw = packet(6, 1352)
    offset = 29+60
    struct.pack_into("<Hfff", raw, offset, 180, .75, -.5, .25)
    raw[offset+30:offset+34] = bytes((70, 71, 72, 73))
    raw[offset+34:offset+38] = bytes((80, 81, 82, 83))
    struct.pack_into("<4f", raw, offset+40, 22., 23., 24., 25.)
    values = decode(raw)["player_observations"]
    assert values["speed_mps"] == 50
    assert values["throttle"] == .75 and values["brake"] == .25
    assert values["tyre_surface_temperature_degC"]["front_left"] == 72
    assert values["tyre_inner_temperature_degC"]["rear_right"] == 81
    assert values["tyre_pressure_native_psi"]["front_right"] == 25
    assert values["pressure_reference"] == "UNSPECIFIED_GAME_NATIVE"
    with pytest.raises(ValueError, match="size"):
        decode(raw[:-1])


def test_f125_status_ers_and_lap_clock_fields_preserve_units():
    raw = packet(7, 1239)
    struct.pack_into("<f", raw, 29+55+5, 35.)
    raw[29+55+27] = 12
    struct.pack_into("<f", raw, 29+55+37, 2_500_000.)
    values = decode(raw)["player_observations"]
    assert values["fuel_in_tank_native"] == 35
    assert values["tyre_age_laps"] == 12
    assert values["ers_energy_j"] == 2_500_000
    lap = packet(2, 1285)
    struct.pack_into("<II", lap, 29+57, 90000, 12345)
    lap[29+57+33] = 4
    values = decode(lap)["player_observations"]
    assert values["last_lap_time_s"] == 90 and values["current_lap_num"] == 4


def test_game_capture_is_lossless_and_segments_flashbacks_without_becoming_real_f1(tmp_path):
    root = tmp_path/"capture"
    writer = CaptureWriter(root, fixture=True)
    a, b = packet(6, 1352), packet(6, 1352, session_time=5., frame=101)
    writer.append(a, 1000)
    writer.append(b, 2000)
    writer.append(b"invalid", 3000)
    manifest = writer.finish()
    assert list(replay(root)) == [(1000, a), (2000, b), (3000, b"invalid")]
    records = [json.loads(line) for line in (root/"observations.jsonl").read_text().splitlines()]
    assert [r["segment"] for r in records] == [0, 1]
    assert all(r["domain"] == "simulated_racing" and r["collection_mode"] == "TEST_FIXTURE" for r in records)
    assert manifest["packet_counts"] == {"6": 2}
    assert not manifest["twelve_lap_coverage_verified"]
    assert sum(manifest["decode_errors"].values()) == 1
    (root/"datagrams.bin").write_bytes(b"changed")
    with pytest.raises(ValueError, match="integrity"):
        list(replay(root))


def test_game_capture_refuses_new_wire_format_and_stops_at_byte_budget(tmp_path):
    raw = packet(6, 1352)
    struct.pack_into("<H", raw, 0, 2026)
    with pytest.raises(ValueError, match="format"):
        decode(raw)
    writer = CaptureWriter(tmp_path/"limited", fixture=True, maximum_bytes=10)
    with pytest.raises(CaptureBudgetReached):
        writer.append(raw, 1)
    assert writer.finish("BYTE_LIMIT")["raw_bytes"] == 0


def test_tyre_sets_for_another_car_are_not_player_observations():
    raw = packet(12, 231, player=1)
    raw[29] = 2
    raw[29+201] = 4
    assert decode(raw)["player_observations"] is None
    raw[29] = 1
    assert decode(raw)["player_observations"]["fitted_tyre_set_index"] == 4
    raw[29+201] = 255
    assert decode(raw)["player_observations"]["fitted_tyre_set_index"] is None
