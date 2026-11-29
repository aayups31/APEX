"""Immutable domain-labelled research lap partitions with explicit source lineage."""

import re
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from apexsim.data.benchmark_guard import assert_development_event
from apexsim.provenance import file_sha256, payload_sha256, write_manifest
from apexsim.research.evidence import check_seal, read_json, seal

DOMAINS = {"formula1", "endurance", "physical_racing", "road_vehicle", "simulated_racing"}
LAP_SCHEMA = pa.schema([
    ("domain", pa.string()), ("origin", pa.string()), ("source_id", pa.string()),
    ("event_id", pa.string()), ("session_id", pa.string()), ("vehicle_id", pa.string()),
    ("stint_id", pa.int64()), ("tyre_age_laps", pa.int64()), ("compound", pa.string()),
    ("end_s", pa.float64()), ("pace_s", pa.float64()), ("clock_id", pa.string()),
    ("pace_truth", pa.string()), ("source_sha256", pa.string()),
])
SENSOR_SCHEMA = pa.schema([
    ("domain", pa.string()), ("origin", pa.string()), ("source_id", pa.string()),
    ("recording_id", pa.string()), ("vehicle_id", pa.string()), ("sensor_id", pa.string()),
    ("channel", pa.string()), ("time_s", pa.float64()), ("available_at_s", pa.float64()),
    ("clock_id", pa.string()), ("value", pa.float64()), ("unit", pa.string()),
    ("observed", pa.bool_()), ("truth", pa.string()), ("source_sha256", pa.string()),
])
SENSOR_RECORD_SCHEMA = pa.schema([
    *SENSOR_SCHEMA,
    ("source_row", pa.int64()), ("provider_label", pa.int64()), ("collection_method", pa.string()),
    ("native_time_index", pa.int64()),
])
SENSORS = {
    "speed": {"canonical_unit": "m/s", "measurement": "vehicle_speed"},
    "tyre_surface_temperature": {"canonical_unit": "degC", "measurement": "surface_temperature"},
    "tyre_internal_temperature": {"canonical_unit": "degC", "measurement": "internal_temperature"},
    "tyre_pressure_absolute": {"canonical_unit": "Pa", "measurement": "absolute_pressure"},
    "tyre_pressure_gauge": {"canonical_unit": "Pa", "measurement": "gauge_pressure"},
    "fuel_mass": {"canonical_unit": "kg", "measurement": "fuel_mass"},
    "ers_energy": {"canonical_unit": "J", "measurement": "energy"},
}


def schema_fingerprint():
    return payload_sha256({"laps": str(LAP_SCHEMA), "samples": str(SENSOR_SCHEMA), "sensors": SENSORS})


def guard_event(domain, event):
    if domain not in DOMAINS:
        raise ValueError("Unknown motorsport research domain")
    if domain == "formula1":
        match = re.fullmatch(r"F1_(\d{4})_R(\d{2})", event)
        if match is None:
            raise ValueError("F1 lake rows require canonical resolved event identity")
        assert_development_event(int(match[1]), int(match[2]), event_id=event)


def freeze_laps(root, rows, sources):
    """Register existing evidence; no remote downloads or cross-domain imputation."""
    root = Path(root)
    if root.exists():
        raise FileExistsError("Research lake output must be a new directory")
    if not rows or not sources:
        raise ValueError("Research lake requires source-bound observations")
    for source in sources.values():
        if (source.get("research_use_reviewed") is not True or not source.get("terms_url")
                or not source.get("origin") or not re.fullmatch(r"[0-9a-f]{64}", source.get("sha256", ""))):
            raise ValueError("Research source lacks reviewed use terms or content lineage")
    unique, duplicates, checked_events = {}, 0, set()
    for row in rows:
        if set(row) != set(LAP_SCHEMA.names):
            raise ValueError("Lap observation schema is incomplete or contains undeclared fields")
        event_key = row["domain"], row["event_id"]
        if event_key not in checked_events:
            guard_event(*event_key)
            checked_events.add(event_key)
        source = sources[row["source_id"]]
        if (row["origin"] != source["origin"] or row["source_sha256"] != source["sha256"]
                or row["domain"] != source["domain"]):
            raise ValueError("Lap source identity or domain differs from provenance")
        if row["pace_truth"] not in ("MEASURED", "FUEL_CORRECTED_PROXY", "SIMULATED"):
            raise ValueError("Undeclared pace truth status")
        if (row["domain"] == "simulated_racing") != (row["pace_truth"] == "SIMULATED"):
            raise ValueError("Simulation truth cannot be relabelled as physical racing")
        if (type(row["tyre_age_laps"]) is not int or row["tyre_age_laps"] < 1
                or not 0 < row["pace_s"] < float("inf") or not 0 < row["end_s"] < float("inf")):
            raise ValueError("Invalid native lap age, pace or clock")
        key = tuple(row[k] for k in ("domain", "origin", "event_id", "session_id", "vehicle_id", "stint_id", "tyre_age_laps"))
        values = {k: v for k, v in row.items() if k not in ("source_id", "source_sha256")}
        if key in unique:
            previous = {k: v for k, v in unique[key].items() if k not in ("source_id", "source_sha256")}
            if values != previous:
                raise ValueError("Conflicting observations from mirrors sharing native timing lineage")
            duplicates += 1
        else:
            unique[key] = row
    groups = {}
    for key in sorted(unique):
        row = unique[key]
        groups.setdefault((row["domain"], row["source_id"], row["event_id"]), []).append(row)
    root.mkdir(parents=True)
    partitions = []
    for i, ((domain, source, event), group) in enumerate(sorted(groups.items())):
        # Provider-controlled names stay in metadata, not filesystem paths.
        relative = f"laps/domain={domain}/part-{i:04d}.parquet"
        path = root/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        table = pa.Table.from_pylist(group, schema=LAP_SCHEMA)
        pq.write_table(table, path, compression="zstd")
        partitions.append({"path": relative, "domain": domain, "source_id": source, "event_id": event,
                           "rows": len(group), "sha256": file_sha256(path)})
    manifest = seal({"schema": "apex-motorsport-research-lake-v1", "schema_sha256": schema_fingerprint(),
                     "sources": sources, "partitions": partitions, "rows": len(unique),
                     "duplicates_removed": duplicates, "domains": dict(Counter(r["domain"] for r in unique.values())),
                     "production_training_authorized": False})
    write_manifest(root/"manifest.json", manifest)
    return manifest


def load_laps(root, *, domain, exclude_events=()):
    """Verify and read only the requested domain and whole-event fold partition."""
    root = Path(root).resolve()
    manifest = read_json(root/"manifest.json")
    check_seal(manifest)
    if manifest["schema_sha256"] != schema_fingerprint() or domain not in DOMAINS:
        raise ValueError("Unsupported research lake schema or domain")
    records = []
    for entry in manifest["partitions"]:
        guard_event(entry["domain"], entry["event_id"])
        if entry["domain"] != domain or entry["event_id"] in exclude_events:
            continue
        path = root/entry["path"]
        if path.is_symlink() or not path.resolve().is_relative_to(root) or file_sha256(path) != entry["sha256"]:
            raise ValueError("Research lake path or partition integrity mismatch")
        table = pq.ParquetFile(path).read()
        if table.schema != LAP_SCHEMA or table.num_rows != entry["rows"]:
            raise ValueError("Research lap partition schema or row count changed")
        for row in table.to_pylist():
            if (row["domain"], row["source_id"], row["event_id"]) != (entry["domain"], entry["source_id"], entry["event_id"]):
                raise ValueError("Research partition disguises event or domain identity")
            records.append(row)
    return records, manifest


def freeze_sensor_recordings(root, recordings, source):
    """Stream independent sensor recordings with native clock and missingness labels."""
    from math import isfinite

    root = Path(root)
    if root.exists():
        raise FileExistsError("Sensor lake output must be a new directory")
    if (source.get("research_use_reviewed") is not True or not source.get("data_license")
            or source.get("domain") not in DOMAINS or source["domain"] == "formula1"):
        raise ValueError("Sensor source needs reviewed data rights and a non-F1 physical/sim domain")
    root.mkdir(parents=True)
    entries = []
    seen_recordings = set()
    for recording, rows in recordings:
        if recording in seen_recordings:
            raise ValueError("Duplicate sensor recording identity")
        seen_recordings.add(recording)
        observed_keys = set()
        for row in rows:
            if set(row) != set(SENSOR_RECORD_SCHEMA.names):
                raise ValueError("Sensor row has incomplete native metadata")
            if (row["recording_id"] != recording or row["domain"] != source["domain"]
                    or row["origin"] != source["origin"] or row["source_sha256"] != source["sha256"]):
                raise ValueError("Sensor row source or domain mismatch")
            if row["channel"] not in SENSORS or row["unit"] != SENSORS[row["channel"]]["canonical_unit"]:
                raise ValueError("Sensor unit or measurement type is ambiguous")
            if source.get("provider_interpolation_mask_present") is False and row["observed"] is True:
                raise ValueError("Unknown provider interpolation cannot be labelled directly observed")
            if (not isfinite(row["time_s"]) or (row["value"] is not None and not isfinite(row["value"]))
                    or (row["available_at_s"] is not None and row["available_at_s"] < row["time_s"])):
                raise ValueError("Sensor value or availability clock is invalid")
            key = row["time_s"], row["channel"], row["sensor_id"]
            if key in observed_keys:
                raise ValueError("Duplicate sensor observation within a recording")
            observed_keys.add(key)
        relative = f"samples/domain={source['domain']}/part-{len(entries):05d}.parquet"
        path = root/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(rows, schema=SENSOR_RECORD_SCHEMA), path, compression="zstd")
        entries.append({"recording_id": recording, "path": relative, "rows": len(rows), "sha256": file_sha256(path)})
    manifest = seal({"schema": "apex-motorsport-sensor-lake-v1", "schema_sha256": payload_sha256(str(SENSOR_RECORD_SCHEMA)),
                     "source": source, "recordings": entries, "rows": sum(e["rows"] for e in entries),
                     "recording_count": len(entries), "production_training_authorized": False})
    write_manifest(root/"manifest.json", manifest)
    return manifest


def sensor_batches(root):
    """Verify immutable source/clock identity while streaming sensor partitions."""
    root = Path(root).resolve()
    manifest = read_json(root/"manifest.json")
    check_seal(manifest)
    if manifest["schema_sha256"] != payload_sha256(str(SENSOR_RECORD_SCHEMA)):
        raise ValueError("Unsupported sensor lake schema")
    source = manifest["source"]
    for entry in manifest["recordings"]:
        path = root/entry["path"]
        if path.is_symlink() or not path.resolve().is_relative_to(root) or file_sha256(path) != entry["sha256"]:
            raise ValueError("Sensor partition path or content mismatch")
        table = pq.ParquetFile(path).read()
        if table.schema != SENSOR_RECORD_SCHEMA or table.num_rows != entry["rows"]:
            raise ValueError("Sensor partition schema or row count mismatch")
        if (set(table.column("recording_id").to_pylist()) != {entry["recording_id"]}
                or set(table.column("domain").to_pylist()) != {source["domain"]}
                or set(table.column("source_sha256").to_pylist()) != {source["sha256"]}):
            raise ValueError("Sensor partition disguises identity or domain")
        yield from table.to_batches()
