"""Build a local DuckDB catalogue from verified, separated Parquet research partitions."""

import argparse
from pathlib import Path

import duckdb
import pyarrow as pa
from apexsim.data.motorsport_lake import (
    LAP_SCHEMA,
    SENSOR_RECORD_SCHEMA,
    load_laps,
    sensor_batches,
)
from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.evidence import check_seal, read_json, seal


def run(laps, sensors, output):
    if output.exists():
        raise FileExistsError("Research catalogue already exists")
    records, lap_manifest = load_laps(laps, domain="formula1")
    sensor_manifest = read_json(sensors/"manifest.json")
    check_seal(sensor_manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(output)) as conn:
        conn.register("_lap_records", pa.Table.from_pylist(records, schema=LAP_SCHEMA))
        conn.execute("CREATE TABLE laps AS SELECT * FROM _lap_records")
        stream = pa.RecordBatchReader.from_batches(SENSOR_RECORD_SCHEMA, sensor_batches(sensors))
        conn.register("_sensor_records", stream)
        conn.execute("CREATE TABLE samples AS SELECT * FROM _sensor_records")
        counts = conn.execute("SELECT domain, count(*) FROM samples GROUP BY domain").fetchall()
        if conn.execute("SELECT count(*) FROM laps").fetchone()[0] != lap_manifest["rows"]:
            raise ValueError("Catalogue lap count mismatch")
        if sum(n for _, n in counts) != sensor_manifest["rows"]:
            raise ValueError("Catalogue sensor count mismatch")
        conn.execute("CHECKPOINT")
    with duckdb.connect(str(output), read_only=True) as conn:
        assert conn.execute("SELECT count(*) FROM laps").fetchone()[0] == len(records)
    return seal({"schema": "apex-motorsport-duckdb-catalog-v1", "duckdb_version": duckdb.__version__,
                 "catalog_sha256": file_sha256(output), "lap_lake_sha256": lap_manifest["content_sha256"],
                 "sensor_lake_sha256": sensor_manifest["content_sha256"], "lap_rows": len(records),
                 "sensor_rows_by_domain": dict(counts), "production_training_authorized": False,
                 "notes": ["Domains retain separate source identity and units.",
                           "Training queries must enforce whole-race exclusion and declared use rights.",
                           "The original Parquet partitions remain the verification authority."]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--laps", type=Path, required=True)
    parser.add_argument("--sensors", type=Path, required=True)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, run(args.laps, args.sensors, args.database))
