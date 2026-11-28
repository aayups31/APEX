"""Screen causal heat-response features on the unchanged R041 F1 pace gate."""

import argparse
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from statistics import median

from apexsim.provenance import write_manifest
from apexsim.research.evidence import check_seal, read_json, seal
from apexsim.research.thermal_memory import summarize
from apexsim.research.tyre_thermal import DEFAULT_PARAMETERS
from audit_compound_outlap_support import EVENTS
from audit_compound_race_context import check_result
from compound_field_evolution import score
from compound_line_proximity import archive_laps
from compound_sector_traffic import load_sources
from compound_speed_profile import samples_for
from confirm_compound_multiseason import canonical_file_sha
from prepare_compound_pit_exit import BASE, FOLDER
from prepare_compound_pit_exit_telemetry import interval_groups

PROTOCOL = BASE / "research/protocols/COMPOUND_THERMAL_MEMORY_V35.md"
OBSERVER = BASE / "apex_engine/src/apexsim/research/thermal_memory.py"


def prepare(data, telemetry, root):
    for doc in (data, telemetry):
        check_seal(doc)
    if data["content_sha256"] != telemetry["dataset_sha256"]:
        raise ValueError("Thermal-memory telemetry belongs to a different cohort")
    histories = [None] * len(data["cases"])
    coverage = {}
    for event, source in sorted(data["sources"].items()):
        native = archive_laps(root, event, source)
        durations = {(end, driver): duration for end, driver, _, duration in native}
        if len(durations) != len(native):
            raise ValueError("Ambiguous native thermal-memory lap clock")
        cases = defaultdict(dict)
        for i, row in enumerate(data["cases"]):
            if str(row["session"]) == event:
                cases[row["driver"]][i] = interval_groups(row, durations)
        binding = telemetry["sources"][event]
        if binding["archive_sha256"] != source["archive_sha256"]:
            raise ValueError("Thermal-memory lap and car archives disagree")
        for driver, rows in cases.items():
            spans = sorted({(g[0][0], g[-1][1]) for groups in rows.values() for g in groups})
            samples = samples_for(
                root, event, source, driver,
                binding["archive_sha256"] if source["provider"] == "FASTF1" else binding["drivers"][str(driver)],
                min(a for a, _ in spans), max(b for _, b in spans),
            )
            cache = {(a, b): summarize(samples, a, b) for a, b in spans}
            for i, groups in rows.items():
                histories[i] = [cache[g[0][0], g[-1][1]] for g in groups]
        selected = [histories[i] for rows in cases.values() for i in rows]
        coverage[event] = {
            "cases": len(selected),
            "current_supported": sum(groups[0]["supported"] for groups in selected),
            "all_groups_supported": sum(all(g["supported"] for g in groups) for groups in selected),
        }
        print(f"Verified thermal histories for {event}: {coverage[event]}", flush=True)
    if any(groups is None for groups in histories):
        raise ValueError("Missing thermal-memory case")
    return seal({
        "schema": "compound-thermal-memory-features-v35",
        "dataset_sha256": data["content_sha256"],
        "telemetry_sha256": telemetry["content_sha256"],
        "protocol_sha256_lf": canonical_file_sha(PROTOCOL),
        "observer_sha256_lf": canonical_file_sha(OBSERVER),
        "thermal_parameters": asdict(DEFAULT_PARAMETERS),
        "source_sha256_lf": canonical_file_sha(Path(__file__)),
        "coverage": coverage, "histories": histories,
    })


def matrices(data, base, observed):
    """Validate receipt identity and input cutoffs even in offline model replays."""
    check_seal(observed)
    if (
        observed["dataset_sha256"] != data["content_sha256"]
        or observed["protocol_sha256_lf"] != canonical_file_sha(PROTOCOL)
        or observed["observer_sha256_lf"] != canonical_file_sha(OBSERVER)
        or observed["source_sha256_lf"] != canonical_file_sha(Path(__file__))
        or observed["thermal_parameters"] != asdict(DEFAULT_PARAMETERS)
    ):
        raise ValueError("Thermal-memory cohort, protocol or implementation changed")
    controls, candidate = [], []
    for row, values, groups in zip(data["cases"], base, observed["histories"], strict=True):
        expected = [row["current_history"][-1], row["reference_history"][2], row["reference_history"][-1]]
        if len(groups) != 3 or any(
            not g["start_s"] < g["end_s"] <= row["forecast_at_s"] or g["end_s"] != p["end_s"]
            for g, p in zip(groups, expected, strict=True)
        ):
            raise ValueError("Thermal-memory group exceeds its forecast cutoff or history")
        controls.append(values + [v for group in groups for v in group["exposure"]])
        candidate.append(controls[-1] + [v for group in groups for v in group["memory"]])
    return controls, candidate


def study(data, baseline, base, observed):
    control_matrix, candidate_matrix = matrices(data, base, observed)
    control, candidate = score(data, control_matrix), score(data, candidate_matrix)
    reference = baseline["results"]["nomination_practice_ridge"]
    results = {"exposure_control": control, "thermal_memory": candidate}
    audits = {}
    for name, result in results.items():
        flags = {"development_qualified": result["qualified"], "new_holdout_acquisition_allowed": result["qualified"]}
        audits[name] = check_result(data, seal({"result": result, **flags}))
    failures = set(candidate["failed_events"])
    repaired = sorted(set(EVENTS) - failures)
    sensitivities = [g["initial_20k_half_width_k"] for groups in observed["histories"] for g in groups if g["supported"]]
    return seal({
        "schema": "compound-thermal-memory-development-v35",
        "dataset_sha256": data["content_sha256"], "baseline_sha256": baseline["content_sha256"],
        "features_sha256": observed["content_sha256"],
        "protocol_sha256_lf": canonical_file_sha(PROTOCOL),
        "observer_sha256_lf": canonical_file_sha(OBSERVER),
        "source_sha256_lf": canonical_file_sha(Path(__file__)),
        "results": results, "audits": audits,
        "persistent_failures_passing": repaired,
        "gained_events": sorted(set(reference["failed_events"]) - failures),
        "lost_events": sorted(failures - set(reference["failed_events"])),
        "median_initial_20k_half_width_k": [median(v[j] for v in sensitivities) for j in (0, 1)] if sensitivities else None,
        "continue_direction": bool(repaired) and all(
            len(failures) < len(other["failed_events"]) and candidate["macro_mae_s"] < other["macro_mae_s"]
            for other in (reference, control)
        ),
        "development_qualified": candidate["qualified"],
        "new_holdout_acquisition_allowed": candidate["qualified"],
        "candidate_accepted": False, "production_promotion": False,
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-root", type=Path, default=BASE / ".cache")
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data, baseline, base = load_sources()
    telemetry = read_json(FOLDER / "compound-v24-telemetry.json")
    check_seal(telemetry)
    if args.prepare:
        write_manifest(args.features, prepare(data, telemetry, args.native_root))
    observed = read_json(args.features)
    if observed["telemetry_sha256"] != telemetry["content_sha256"]:
        raise ValueError("Thermal-memory feature receipt uses different telemetry")
    write_manifest(args.output, study(data, baseline, base, observed))
