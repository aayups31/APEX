"""Reload V38 checkpoints, replay frozen decisions and audit sampled uncertainty."""

import argparse
import json
from pathlib import Path
from statistics import median

import numpy as np
import torch
from apexsim.data.motorsport_lake import load_laps
from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.compound_readiness import crossing
from apexsim.research.evidence import check_seal, compare_numeric, read_json, seal
from apexsim.research.pace_dynamics import imagine, make_model, windows
from compound_alternatives import bounded
from compound_predictability import verified
from compound_residual_dynamics import PROTOCOL, residual_predict
from compound_sector_traffic import load_sources
from confirm_compound_multiseason import canonical_file_sha
from diagnose_compound_line import score_forecasts
from prepare_compound_pit_exit import BASE
from prepare_motorsport_lake import identity


def run(candidate, lake, checkpoints):
    check_seal(candidate)
    family = candidate["schema"].removeprefix("compound-residual-dynamics-").removesuffix("-v38")
    if family not in ("gru", "rssm"):
        raise ValueError("Unsupported residual dynamics artifact")
    for key, path in (
        ("source_sha256_lf", BASE/"research/scripts/compound_residual_dynamics.py"),
        ("dynamics_sha256_lf", BASE/"apex_engine/src/apexsim/research/pace_dynamics.py"),
        ("protocol_sha256_lf", PROTOCOL),
    ):
        if candidate[key] != canonical_file_sha(path):
            raise ValueError("Residual dynamics source or protocol changed")
    data, baseline, _ = load_sources()
    if candidate["dataset_sha256"] != data["content_sha256"] or candidate["baseline_sha256"] != baseline["content_sha256"]:
        raise ValueError("Residual replay cohort or baseline mismatch")
    rows = data["cases"]
    baseline_result = baseline["results"]["nomination_practice_ridge"]
    frozen = {p["index"]: p for p in baseline_result["predictions"]}
    original_diagnostics = {p["index"]: p for p in candidate["prior_trajectory_diagnostics"]}
    forecasts, probabilities, covered, widths, labels, prevalence = {}, [], [], [], [], []
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    for event, fold in candidate["folds"].items():
        native, receipt = load_laps(lake, domain="formula1", exclude_events=(identity(event),))
        blocks = windows(native)
        if (fold["canonical_excluded_event"] != identity(event)
                or identity(event) in fold["training_events"]
                or sorted({b["event_id"] for b in blocks}) != fold["training_events"]
                or len(native) != fold["training_laps"] or len(blocks) != fold["training_windows"]
                or receipt["content_sha256"] != fold["lake_sha256"]):
            raise ValueError("Residual replay training corpus or race exclusion changed")
        checkpoint = checkpoints/family/event/"dynamics.pt"
        if file_sha256(checkpoint) != fold["checkpoint_sha256"]:
            raise ValueError("Residual dynamics checkpoint changed")
        model = make_model(family)
        model.load_state_dict(torch.load(checkpoint, weights_only=True))
        model.eval()
        ids = [i for i, r in enumerate(rows) if str(r["session"]) == event]
        selected = [rows[i] for i in ids]
        draws = imagine(model, selected, family)
        base = np.asarray([frozen[i]["laps_s"] for i in ids])
        center = np.asarray([median(r["current_prefix_s"]) for r in selected])[:, None]
        offsets = base-center
        point = base+residual_predict(fold["readout"], np.concatenate((draws.mean(axis=0), offsets), axis=1))
        joint = base+residual_predict(fold["readout"], np.concatenate((draws, np.broadcast_to(offsets, draws.shape)), axis=2))
        train = [r for r in rows if str(r["session"]) != event]
        for position, i in enumerate(ids):
            row = rows[i]
            forecasts[i] = bounded(row, point[position])
            prefix = np.asarray(row["current_prefix_s"])
            sample = prefix+np.clip(joint[:, position]-prefix, -2, 2)
            reference = np.asarray(row["reference_target_s"])
            contrast = (median(reference)-np.median(sample, axis=1), np.median(reference-sample, axis=1))
            p = [float(np.mean([crossing(row[key], float(v)) for v in values]))
                 for key, values in zip(("prefix_s", "pairwise_prefix_s"), contrast, strict=True)]
            bounds = np.quantile(sample, [.1, .9], axis=0)
            replayed = {"index": i, "event": event, "crossover_probability": p, "interval_80_s": bounds.tolist()}
            compare_numeric(replayed, original_diagnostics[i])
            actual = np.asarray(row["current_target_s"])
            covered.extend(((actual >= bounds[0]) & (actual <= bounds[1])).tolist())
            widths.extend((bounds[1]-bounds[0]).tolist())
            probabilities.extend(p)
            for start, target in (("prefix_s", "actual_s"), ("pairwise_prefix_s", "pairwise_actual_s")):
                labels.append(crossing(row[start], row[target]))
                prevalence.append(float(np.mean([crossing(r[start], r[target]) for r in train])))
    result = score_forecasts(rows, data["sources"], forecasts)
    compare_numeric(json.loads(json.dumps(result)), candidate["result"])
    independent = verified(result, data)
    errors = {f["event"]: np.mean([m["mae_s"] for m in f["labels"]]) for f in result["folds"] if f["cases"]}
    base_errors = {f["event"]: np.mean([m["mae_s"] for m in f["labels"]]) for f in baseline_result["folds"] if f["cases"]}
    differences = np.asarray([errors[e]-v for e, v in base_errors.items()])
    rng = np.random.default_rng(38043)
    bootstrap = np.mean(rng.choice(differences, size=(10000, len(differences))), axis=1)
    p, y = np.asarray(probabilities), np.asarray(labels)
    bins = []
    for low, high in ((0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.00001)):
        keep = (p >= low) & (p < high)
        bins.append({"range": [low, min(high, 1)], "count": int(keep.sum()),
                     "mean_probability": float(p[keep].mean()) if keep.any() else None,
                     "observed_frequency": float(y[keep].mean()) if keep.any() else None})
    return seal({"schema": "compound-residual-dynamics-audit-v38", "family": family,
                 "candidate_sha256": candidate["content_sha256"], "source_sha256_lf": canonical_file_sha(Path(__file__)),
                 "checkpoints_reloaded": len(candidate["folds"]), "replayed_forecasts": len(forecasts),
                 "original_decisions_reproduced": True, "sampled_diagnostics_reproduced": True,
                 "independent_gate_audit": independent,
                 "race_resampled_95_interval_minus_baseline_s": np.quantile(bootstrap, [.025, .975]).tolist(),
                 "lower_mae_races": int((differences < 0).sum()), "crossover_brier": float(np.mean((p-y)**2)),
                 "always_no_crossover_brier": float(y.mean()),
                 "race_excluded_prevalence_brier": float(np.mean((np.asarray(prevalence)-y)**2)),
                 "marginal_80_interval_coverage": float(np.mean(covered)),
                 "mean_marginal_80_interval_width_s": float(np.mean(widths)), "calibration_bins": bins,
                 "uncertainty_scope": "PRIOR_LATENT_ONLY" if family == "rssm" else "DETERMINISTIC_DEGENERATE",
                 "parameter_uncertainty_included": False, "posthoc_diagnostic_only": True,
                 "r041_closed": False, "gate_changed": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--lake", type=Path, required=True)
    parser.add_argument("--checkpoints", type=Path, default=BASE/".cache/r041-v38-checkpoints")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, run(read_json(args.candidate), args.lake, args.checkpoints))
