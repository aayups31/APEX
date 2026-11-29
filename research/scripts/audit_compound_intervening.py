"""Exploratory timing context between original and diagnostic R041 cutoffs."""

import argparse
from bisect import bisect_left
from pathlib import Path
from statistics import median

import numpy as np
from apexsim.provenance import write_manifest
from apexsim.research.evidence import check_seal, read_json, seal
from audit_compound_same_phase_support import clean_field
from compound_field_evolution import index_field, snapshot
from compound_line_proximity import archive_laps
from compound_sector_traffic import load_sources
from confirm_compound_multiseason import canonical_file_sha
from prepare_compound_pit_exit import BASE


def timing_gap(native, driver, cutoff):
    ordered = sorted((end, peer) for end, peer, _, _ in native)
    stop = bisect_left(ordered, (cutoff,))
    for stamp, peer in reversed(ordered[:stop]):
        if cutoff-stamp > 10:
            break
        if peer != driver:
            return cutoff-stamp
    return None


def run(histories, root):
    data, baseline, _ = load_sources()
    check_seal(histories)
    if histories["dataset_sha256"] != data["content_sha256"]:
        raise ValueError("Intervening histories use a different cohort")
    predictions = {p["index"]: p for p in baseline["results"]["nomination_practice_ridge"]["predictions"]}
    cases = [None]*len(data["cases"])
    for event, source in data["sources"].items():
        index = index_field(clean_field(root, event, source))
        native = archive_laps(root, event, source)
        for i, row in enumerate(data["cases"]):
            if str(row["session"]) != event:
                continue
            history = histories["histories"][i]
            original = snapshot(index, row["driver"], row["forecast_at_s"])
            diagnostics = {}
            for n in (5, 7, 9):
                cutoff = history["ends_s"][n-1]
                later = snapshot(index, row["driver"], cutoff)
                changes = [later[d]["level"]-original[d]["level"] for d in original.keys() & later.keys()
                           if later[d]["stint"] == original[d]["stint"]]
                own = median(history["paces_s"][n-3:n])-median(row["current_prefix_s"])
                diagnostics[str(n)] = {"diagnostic_cutoff_s": cutoff, "matched_peers": len(changes),
                                       "field_change_s": median(changes) if len(changes)>=3 else None,
                                       "own_change_s": own,
                                       "previous_finish_gap_s": timing_gap(native, row["driver"], cutoff)}
            cases[i] = {"index": i, "event": event, "original_finish_gap_s": timing_gap(native, row["driver"], row["forecast_at_s"]),
                        "baseline_target_residual_s": median(row["current_target_s"])-median(predictions[i]["laps_s"]),
                        "diagnostics": diagnostics}
    correlations = {}
    for n in ("5", "7", "9"):
        supported = [r for r in cases if r["diagnostics"][n]["field_change_s"] is not None]
        target = [r["baseline_target_residual_s"] for r in supported]
        own = [r["diagnostics"][n]["own_change_s"] for r in supported]
        field = [r["diagnostics"][n]["field_change_s"] for r in supported]
        correlations[n] = {"cases_with_three_matched_peers": len(supported),
                           "residual_vs_own_change": float(np.corrcoef(target, own)[0, 1]),
                           "residual_vs_field_change": float(np.corrcoef(target, field)[0, 1]),
                           "residual_vs_own_minus_field": float(np.corrcoef(target, np.asarray(own)-field)[0, 1])}
    return seal({"schema": "compound-intervening-timing-diagnostic-v36",
                 "source_sha256_lf": canonical_file_sha(Path(__file__)), "dataset_sha256": data["content_sha256"],
                 "histories_sha256": histories["content_sha256"], "exploratory_only": True,
                 "original_cutoff_candidate": False, "correlations": correlations, "cases": cases,
                 "limitation": "Timing-line gaps are not continuous on-track proximity. Correlations do not identify physical causes or driver intention."})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--histories", type=Path, required=True)
    parser.add_argument("--native-root", type=Path, default=BASE/".cache")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, run(read_json(args.histories), args.native_root))
