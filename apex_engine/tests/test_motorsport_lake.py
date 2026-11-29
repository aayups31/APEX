from copy import deepcopy
from pathlib import Path
from runpy import run_path

import pytest

from apexsim.data.benchmark_guard import protected_events
from apexsim.data.motorsport_lake import freeze_laps, freeze_sensor_recordings, load_laps, sensor_batches


def observations():
    source = {"domain": "formula1", "origin": "official_f1_live_timing", "sha256": "a"*64,
              "research_use_reviewed": True, "terms_url": "https://example.org/terms"}
    row = {"domain": "formula1", "origin": source["origin"], "source_id": "native",
           "event_id": "F1_2025_R01", "session_id": "R", "vehicle_id": "1", "stint_id": 1,
           "tyre_age_laps": 2, "compound": "MEDIUM", "end_s": 100., "pace_s": 90.,
           "clock_id": "UTC_UNIX_SECONDS", "pace_truth": "FUEL_CORRECTED_PROXY", "source_sha256": "a"*64}
    return row, {"native": source}


def test_lake_deduplicates_common_timing_lineage_and_checks_partition_bytes(tmp_path):
    row, sources = observations()
    mirror = {**row, "source_id": "mirror", "source_sha256": "b"*64}
    sources["mirror"] = {**sources["native"], "sha256": "b"*64}
    root = tmp_path/"lake"
    manifest = freeze_laps(root, [row, mirror], sources)
    assert manifest["rows"] == 1 and manifest["duplicates_removed"] == 1
    actual, _ = load_laps(root, domain="formula1")
    assert actual == [row]
    path = root/manifest["partitions"][0]["path"]
    path.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="integrity"):
        load_laps(root, domain="formula1")
    # A held-out partition is excluded before its payload is opened.
    assert load_laps(root, domain="formula1", exclude_events=(row["event_id"],))[0] == []


def test_lake_rejects_benchmark_events_unknown_rights_and_mirror_conflicts(tmp_path):
    row, sources = observations()
    year, number = next(iter(protected_events()))
    row["event_id"] = f"F1_{year}_R{number:02d}"
    with pytest.raises(ValueError, match="benchmark"):
        freeze_laps(tmp_path/"reserved", [row], sources)
    assert not (tmp_path/"reserved").exists()
    row["event_id"] = "F1_2025_R01"
    denied = deepcopy(sources)
    denied["native"]["research_use_reviewed"] = False
    with pytest.raises(ValueError, match="terms"):
        freeze_laps(tmp_path/"rights", [row], denied)
    with pytest.raises(ValueError, match="Conflicting"):
        freeze_laps(tmp_path/"conflict", [row, {**row, "pace_s": 91.}], sources)


def test_simulated_data_cannot_be_marked_as_measured_f1(tmp_path):
    row, sources = observations()
    row["pace_truth"] = "SIMULATED"
    with pytest.raises(ValueError, match="Simulation"):
        freeze_laps(tmp_path/"domain", [row], sources)


def sensor_observations():
    source = {"research_use_reviewed": True, "data_license": "CC-BY-4.0", "domain": "road_vehicle",
              "origin": "fixture", "sha256": "b"*64, "provider_interpolation_mask_present": False}
    row = {"domain": "road_vehicle", "origin": "fixture", "source_id": "example", "recording_id": "run1",
           "vehicle_id": "UNKNOWN", "sensor_id": "IN_TYRE", "channel": "tyre_internal_temperature",
           "time_s": 15., "available_at_s": None, "clock_id": "RELATIVE_15S_PACKET_INDEX",
           "value": 25., "unit": "degC", "observed": None, "truth": "PROVIDER_PROCESSED_UNKNOWN_INTERPOLATION",
           "source_sha256": "b"*64, "source_row": 0, "provider_label": 0,
           "collection_method": "Normal", "native_time_index": 1}
    return row, source


def test_sensor_lake_preserves_internal_temperature_and_unknown_arrival_clock(tmp_path):
    row, source = sensor_observations()
    root = tmp_path/"sensors"
    freeze_sensor_recordings(root, [("run1", [row])], source)
    batch, = list(sensor_batches(root))
    assert batch.to_pylist() == [row]
    # Unknown interpolation cannot be promoted to a direct measurement.
    with pytest.raises(ValueError, match="interpolation"):
        freeze_sensor_recordings(tmp_path/"wrong", [("run1", [{**row, "observed": True}])], source)
    with pytest.raises(ValueError, match="unit"):
        freeze_sensor_recordings(tmp_path/"unit", [("run1", [{**row, "unit": "K"}])], source)


def test_catalog_reopens_with_separate_f1_and_sensor_domains(tmp_path):
    root = Path(__file__).resolve().parents[2]
    study = run_path(str(root/"research/scripts/build_motorsport_catalog.py"))
    row, sources = observations()
    freeze_laps(tmp_path/"laps", [row], sources)
    sensor, source = sensor_observations()
    freeze_sensor_recordings(tmp_path/"sensors", [("run1", [sensor])], source)
    receipt = study["run"](tmp_path/"laps", tmp_path/"sensors", tmp_path/"catalog.duckdb")
    assert receipt["lap_rows"] == 1 and receipt["sensor_rows_by_domain"] == {"road_vehicle": 1}
    assert not receipt["production_training_authorized"]
