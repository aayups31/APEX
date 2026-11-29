"""Acquire the CC BY 4.0 road-vehicle tyre sensor dataset into a separate domain."""

import argparse
from hashlib import sha1
from pathlib import Path

import pandas as pd
import requests
from apexsim.data.motorsport_lake import freeze_sensor_recordings
from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.evidence import seal

REPOSITORY = "kerzeyc/tire-monitoring-dataset"
REVISION = "b05ce1c86d3d3fdbe62b7ef2f4f01f7745983cc3"
BASE = "https://raw.githubusercontent.com/"+REPOSITORY+"/"+REVISION+"/"


def acquire(root):
    root.mkdir(parents=True, exist_ok=True)
    response = requests.get(f"https://api.github.com/repos/{REPOSITORY}/git/trees/{REVISION}", timeout=30)
    response.raise_for_status()
    expected = {row["path"]: row for row in response.json()["tree"]}
    for name in ("README.md", "LICENSE.txt", "tire_monitoring_dataset.csv"):
        path = root/name
        if not path.exists():
            response = requests.get(BASE+name, timeout=(15, 60))
            response.raise_for_status()
            if len(response.content) != expected[name]["size"] or len(response.content) > 10**7:
                raise ValueError("Tyre sensor download differs from expected bounded size")
            path.write_bytes(response.content)
        body = path.read_bytes()
        digest = sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()
        if digest != expected[name]["sha"]:
            raise ValueError("Tyre sensor file differs from pinned Git blob")
    return root


def recordings(frame, digest):
    columns = {"Unit_ID", "Time_Step", "Pressure", "Temperature", "Speed", "Label", "Collection_Method"}
    if set(frame.columns) != columns:
        raise ValueError("Tyre sensor source schema changed")
    for unit, group in frame.groupby("Unit_ID", sort=True):
        group = group.sort_values("Time_Step")
        if group.Time_Step.duplicated().any():
            raise ValueError("Duplicate native packet index")
        rows = []
        for index, raw in group.iterrows():
            for channel, value, unit_name in (
                ("tyre_internal_temperature", raw.Temperature, "degC"),
                ("tyre_pressure_gauge", raw.Pressure*1000, "Pa"),
                ("speed", raw.Speed/3.6, "m/s"),
            ):
                rows.append({"domain": "road_vehicle", "origin": "kerzeyc_tyre_sensors", "source_id": REPOSITORY,
                             "recording_id": str(unit), "vehicle_id": "UNKNOWN_VEHICLE", "sensor_id": "IN_TYRE_SP49",
                             "channel": channel, "time_s": float(raw.Time_Step*15), "available_at_s": None,
                             "clock_id": f"{unit}:RELATIVE_15S_PACKET_INDEX", "value": float(value), "unit": unit_name,
                             "observed": None, "truth": "PROVIDER_PROCESSED_UNKNOWN_INTERPOLATION",
                             "source_sha256": digest, "source_row": int(index), "provider_label": int(raw.Label),
                             "collection_method": str(raw.Collection_Method), "native_time_index": int(raw.Time_Step)})
        yield str(unit), rows


def run(raw_root, lake):
    acquire(raw_root)
    license_text = (raw_root/"LICENSE.txt").read_text(encoding="utf-8")
    if "Attribution 4.0 International" not in license_text:
        raise ValueError("Pinned data license is not the reviewed CC BY 4.0 license")
    path = raw_root/"tire_monitoring_dataset.csv"
    frame = pd.read_csv(path)
    source = {"domain": "road_vehicle", "origin": "kerzeyc_tyre_sensors", "sha256": file_sha256(path),
              "research_use_reviewed": True, "data_license": "CC-BY-4.0", "terms_url": BASE+"LICENSE.txt",
              "revision": REVISION, "license_sha256": file_sha256(raw_root/"LICENSE.txt"),
              "absolute_timestamps_present": False, "surface_temperature_present": False,
              "pressure_reference": "GAUGE", "arrival_times_present": False,
              "causal_sample_availability_verified": False, "provider_interpolation_mask_present": False,
              "pace_forecast_training_authorized": False}
    manifest = freeze_sensor_recordings(lake, recordings(frame, source["sha256"]), source)
    return seal({"schema": "apex-tire-monitoring-acquisition-v1", "source": source,
                 "native_rows": len(frame), "sensor_rows": manifest["rows"], "recordings": manifest["recording_count"],
                 "lake_sha256": manifest["content_sha256"], "twelve_lap_coverage_verified": False,
                 "r041_training_source": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--lake", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, run(args.raw, args.lake))
