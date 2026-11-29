from copy import deepcopy

import pytest

from apexsim.data.benchmark_guard import protected_events
from apexsim.data.motorsport_lake import freeze_laps, load_laps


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
