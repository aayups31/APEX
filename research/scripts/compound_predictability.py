"""Matched-target, later-observation diagnostics for the original R041 cohort."""

import argparse
import json
from itertools import pairwise
from pathlib import Path
from statistics import median

import numpy as np
from apexsim.provenance import write_manifest
from apexsim.research.evidence import check_seal, compare_numeric, read_json, seal
from audit_compound_outlap_support import EVENTS
from audit_compound_race_context import check_result
from audit_compound_same_phase_support import clean_field
from compound_field_evolution import score
from compound_sector_traffic import load_sources
from confirm_compound_multiseason import canonical_file_sha
from diagnose_compound_line import score_forecasts
from prepare_compound_pit_exit import BASE

PROTOCOL = BASE / "research/protocols/COMPOUND_PREDICTABILITY_V36.md"


def prepare(data, root):
    output = [None] * len(data["cases"])
    for event, source in sorted(data["sources"].items()):
        stints = {(s["driver"], s["stint"]): s for s in clean_field(root, event, source)}
        for i, row in enumerate(data["cases"]):
            if str(row["session"]) != event:
                continue
            stint = stints[row["driver"], row["stints"][1]]
            ages = row["ages"]
            pace = [stint["values"][age] for age in ages]
            ends = [stint["ends"][age] for age in ages]
            compare_numeric(pace[:3], row["current_prefix_s"], atol=1e-9, rtol=0)
            compare_numeric(pace[-3:], row["current_target_s"], atol=1e-9, rtol=0)
            if ends[2] != row["forecast_at_s"] or any(b <= a for a, b in pairwise(ends)):
                raise ValueError("Matched-window native clock mismatch")
            output[i] = {"paces_s": pace, "ends_s": ends}
        print(f"Rebuilt fixed-target histories for {event}", flush=True)
    if any(row is None for row in output):
        raise ValueError("Missing matched-window history")
    return seal({"schema": "compound-matched-window-inputs-v36", "dataset_sha256": data["content_sha256"],
                 "sources": data["sources"], "histories": output,
                 "source_sha256_lf": canonical_file_sha(Path(__file__)),
                 "protocol_sha256_lf": canonical_file_sha(PROTOCOL)})


def inputs(row, history, observed):
    """Expose only the observed prefix; later paces never enter this function."""
    if observed not in (3, 5, 7, 9):
        raise ValueError("Unregistered observed length")
    pace = history["paces_s"][:observed]
    clock = history["ends_s"][:observed]
    if (
        len(pace) != observed or len(clock) != observed
        or not np.isfinite([*pace, *clock]).all()
        or any(b <= a for a, b in pairwise(clock))
        or clock[2] != row["forecast_at_s"]
    ):
        raise ValueError("Invalid matched-window observed prefix")
    compare_numeric(pace[:3], row["current_prefix_s"], atol=1e-9, rtol=0)
    return [p - q for p, q in zip(pace[-3:], row["current_prefix_s"], strict=True)], pace[-3:]


def verified(result, data):
    return check_result(data, seal({"result": result, "development_qualified": result["qualified"],
                                  "new_holdout_acquisition_allowed": result["qualified"]}))


def study(data, baseline, base, histories):
    check_seal(histories)
    if (histories["dataset_sha256"] != data["content_sha256"] or histories["sources"] != data["sources"]
            or histories["protocol_sha256_lf"] != canonical_file_sha(PROTOCOL)
            or histories["source_sha256_lf"] != canonical_file_sha(Path(__file__))):
        raise ValueError("Matched-window input provenance changed")
    lengths = {}
    frozen = baseline["results"]["nomination_practice_ridge"]
    for n in (3, 5, 7, 9):
        observations = [inputs(row, history, n) for row, history in zip(data["cases"], histories["histories"], strict=True)]
        matrix = [x + extra for x, (extra, _) in zip(base, observations, strict=True)]
        ridge = score(data, matrix)
        persistence = {}
        for i, (row, (_, recent)) in enumerate(zip(data["cases"], observations, strict=True)):
            prefix = np.asarray(row["current_prefix_s"])
            raw = np.asarray(recent) - prefix
            persistence[i] = ((np.clip(raw, -2, 2) + prefix).tolist(), int(np.count_nonzero(np.abs(raw) > 2)))
        persist = score_forecasts(data["cases"], data["sources"], persistence)
        lengths[str(n)] = {
            "diagnostic_only": n != 3,
            "target_offsets_after_cutoff_laps": [10-n, 11-n, 12-n],
            "ridge": ridge, "recent_persistence": persist,
            "ridge_audit": verified(ridge, data), "persistence_audit": verified(persist, data),
            "persistent_failures_passing": sorted(set(EVENTS) - set(ridge["failed_events"])),
            "cutoff_clocks_s": [history["ends_s"][n-1] for history in histories["histories"]],
        }
        if n == 3:
            compare_numeric(json.loads(json.dumps(ridge["predictions"])), frozen["predictions"], atol=1e-9, rtol=1e-9)
        print(f"Observed {n}: ridge {24-len(ridge['failed_events'])}/24, MAE {ridge['macro_mae_s']:.6f}", flush=True)
    changes = {}
    for n in (5, 7, 9):
        shifts = [median(h["paces_s"][n-3:n]) - median(r["current_prefix_s"])
                  for r, h in zip(data["cases"], histories["histories"], strict=True)]
        forecast_by_index = {p["index"]: p for p in frozen["predictions"]}
        residual = [median(r["current_target_s"])-median(forecast_by_index[i]["laps_s"])
                    for i, r in enumerate(data["cases"])]
        changes[str(n)] = {"pace_shift_s": shifts, "correlation_with_frozen_forecast_residual": float(np.corrcoef(shifts, residual)[0, 1])}
    return seal({"schema": "compound-predictability-development-v36", "dataset_sha256": data["content_sha256"],
                 "baseline_sha256": baseline["content_sha256"], "histories_sha256": histories["content_sha256"],
                 "source_sha256_lf": canonical_file_sha(Path(__file__)), "protocol_sha256_lf": canonical_file_sha(PROTOCOL),
                 "observed_lengths": lengths, "intervening_changes": changes,
                 "development_qualified": lengths["3"]["ridge"]["qualified"],
                 "new_holdout_acquisition_allowed": False, "candidate_accepted": False, "production_promotion": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-root", type=Path, default=BASE / ".cache")
    parser.add_argument("--histories", type=Path, required=True)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data, baseline, base = load_sources()
    if args.prepare:
        write_manifest(args.histories, prepare(data, args.native_root))
    write_manifest(args.output, study(data, baseline, base, read_json(args.histories)))
