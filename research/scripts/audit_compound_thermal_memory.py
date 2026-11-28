"""Reconcile R041 thermal forecasts with immutable gates and fuel-stable labels."""

import argparse
from pathlib import Path

from apexsim.provenance import write_manifest
from apexsim.research.evidence import check_seal, read_json, seal
from audit_compound_outlap_support import EVENTS
from audit_compound_race_context import check_result
from confirm_compound_multiseason import canonical_file_sha
from prepare_compound_pit_exit import FOLDER


def decision_counts(records, predictions, events=None):
    lookup = {p["index"]: p for p in predictions}
    if set(lookup) != {r["index"] for r in records} or len(lookup) != len(predictions):
        raise ValueError("Thermal decision audit has inconsistent case indices")
    count = {"stable_decisions": 0, "stable_errors": 0, "sensitive_decisions": 0, "sensitive_errors": 0}
    for record in records:
        p = lookup[record["index"]]
        if p["event"] != record["event"]:
            raise ValueError("Thermal decision audit event mismatch")
        if events is not None and p["event"] not in events:
            continue
        for stable, observed, called in zip(record["stable"], record["observed"], p["crossings"], strict=True):
            label = "stable" if stable else "sensitive"
            count[label + "_decisions"] += 1
            count[label + "_errors"] += observed != called
    return count


def audit():
    cohort, baseline, features, current, fuel = [read_json(FOLDER / f"compound-{name}.json") for name in (
        "v24-cohort", "v24-development", "v35-thermal-features", "v35-development", "v24-residual-audit",
    )]
    for doc in (cohort, baseline, features, current, fuel):
        check_seal(doc)
    if (
        any(doc["dataset_sha256"] != cohort["content_sha256"] for doc in (baseline, features, current, fuel))
        or current["features_sha256"] != features["content_sha256"]
        or current["baseline_sha256"] != baseline["content_sha256"]
        or fuel["result_sha256"] != baseline["content_sha256"]
    ):
        raise ValueError("Thermal-memory closure evidence sources disagree")
    arms = {"frozen_baseline": baseline["results"]["nomination_practice_ridge"], **current["results"]}
    results = {}
    for name, result in arms.items():
        checked = check_result(cohort, seal({
            "result": result, "development_qualified": result["qualified"],
            "new_holdout_acquisition_allowed": result["qualified"],
        }))
        results[name] = {
            "gate_audit": checked,
            "all_cases": decision_counts(fuel["cases"], result["predictions"]),
            "persistent_cases": decision_counts(fuel["cases"], result["predictions"], EVENTS),
        }
    if current["development_qualified"] != current["results"]["thermal_memory"]["qualified"]:
        raise ValueError("Thermal-memory development qualification changed")
    horizons = sorted({tuple(age - row["current_history"][-1]["age"] for age in row["ages"][-3:])
                       for row in cohort["cases"]})
    if horizons != [(7, 8, 9)]:
        raise ValueError("R041 target lap offsets changed")
    return seal({
        "schema": "compound-thermal-memory-failure-audit-v35",
        "source_sha256_lf": canonical_file_sha(Path(__file__)),
        "target_offsets_after_cutoff_laps": [list(offsets) for offsets in horizons],
        "features_sha256": features["content_sha256"], "development_sha256": current["content_sha256"],
        "fuel_sha256": fuel["content_sha256"], "results": results,
        "persistent_coverage": {key: sum(features["coverage"][e][key] for e in EVENTS)
                                for key in ("cases", "current_supported", "all_groups_supported")},
        "fresh_confirmation_run": False, "r041_closed": False,
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    write_manifest(parser.parse_args().output, audit())
