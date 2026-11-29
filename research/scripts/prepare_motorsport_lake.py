"""Import full clean native stint histories from APEX's existing R041 archives."""

import argparse
from pathlib import Path

from apexsim.data.motorsport_lake import freeze_laps
from apexsim.provenance import write_manifest
from apexsim.research.evidence import seal
from audit_compound_same_phase_support import clean_field
from compound_sector_traffic import load_sources
from confirm_compound_multiseason import canonical_file_sha
from prepare_compound_pit_exit import BASE, MAPPING


def identity(event):
    if event.startswith("F1_"):
        return event
    number, meeting, _ = MAPPING[int(event)]
    del meeting
    return f"F1_2025_R{number:02d}"


def prepare(root, output):
    data, _, _ = load_sources()
    sources, records = {}, []
    for event, source in sorted(data["sources"].items()):
        canonical = identity(event)
        fields = clean_field(root, event, source)
        source_id = source["provider"].lower()+"-"+canonical
        sources[source_id] = {
            "domain": "formula1", "origin": "official_f1_live_timing", "event_id": canonical,
            "provider_event_id": event, "sha256": source["archive_sha256"],
            "research_use_reviewed": True, "review_basis": "EXISTING_FROZEN_APEX_DEVELOPMENT_ARCHIVE",
            "terms_url": "https://docs.fastf1.dev/" if source["provider"] == "FASTF1" else "https://openf1.org/",
            "license_id": None, "commercial_reuse_reviewed": False,
        }
        for stint in fields:
            for age in sorted(stint["values"]):
                records.append({"domain": "formula1", "origin": "official_f1_live_timing", "source_id": source_id,
                                "event_id": canonical, "session_id": "R", "vehicle_id": str(stint["driver"]),
                                "stint_id": int(stint["stint"]), "tyre_age_laps": int(age), "compound": stint["compound"],
                                "end_s": float(stint["ends"][age]), "pace_s": float(stint["values"][age]),
                                "clock_id": "UTC_UNIX_SECONDS", "pace_truth": "FUEL_CORRECTED_PROXY",
                                "source_sha256": source["archive_sha256"]})
        print(f"Registered existing full stints: {canonical}", flush=True)
    manifest = freeze_laps(output, records, sources)
    return seal({"schema": "r041-full-native-lake-v38", "lake_sha256": manifest["content_sha256"],
                 "source_sha256_lf": canonical_file_sha(Path(__file__)), "dataset_sha256": data["content_sha256"],
                 "laps": manifest["rows"], "source_events": len(sources), "new_outcomes_acquired": False,
                 "new_external_sources_training_authorized": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-root", type=Path, default=BASE/".cache")
    parser.add_argument("--lake", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, prepare(args.native_root, args.lake))
