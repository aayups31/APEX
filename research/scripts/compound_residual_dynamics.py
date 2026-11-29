"""Train full-stint dynamics and a nested-race residual readout for R041."""

import argparse
from pathlib import Path
from statistics import median

import numpy as np
import torch
from apexsim.data.motorsport_lake import load_laps
from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.compound_allocation import fit, forecast_laps
from apexsim.research.compound_bounded import training_weights
from apexsim.research.compound_readiness import crossing
from apexsim.research.evidence import seal
from apexsim.research.pace_dynamics import imagine, make_model, train, windows
from compound_alternatives import bounded
from compound_predictability import verified
from compound_sector_traffic import load_sources
from confirm_compound_multiseason import canonical_file_sha
from diagnose_compound_line import score_forecasts
from prepare_compound_pit_exit import BASE
from prepare_motorsport_lake import identity
from sklearn.linear_model import Ridge

PROTOCOL = BASE/"research/protocols/COMPOUND_RESIDUAL_RSSM_V38.md"


def residual_fit(x, y, weights):
    center = np.average(x, axis=0, weights=weights)
    scale = np.sqrt(np.average((x-center)**2, axis=0, weights=weights))
    scale[np.ptp(x, axis=0)==0] = 1
    model = Ridge(alpha=10, solver="svd").fit((x-center)/scale, y, sample_weight=weights)
    return {"center": center.tolist(), "scale": scale.tolist(), "coefficients": model.coef_.tolist(), "intercept": model.intercept_.tolist()}


def residual_predict(model, x):
    return (np.asarray(x)-model["center"])/model["scale"] @ np.asarray(model["coefficients"]).T+model["intercept"]


def run(lake, output, family):
    data, baseline, base = load_sources()
    base = np.asarray(base)
    rows = data["cases"]
    frozen = {p["index"]: p for p in baseline["results"]["nomination_practice_ridge"]["predictions"]}
    forecasts, folds, probabilities = {}, {}, []
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    for event in sorted(data["sources"]):
        test_ids = [i for i, r in enumerate(rows) if str(r["session"]) == event]
        if not test_ids:
            continue
        train_ids = [i for i, r in enumerate(rows) if str(r["session"]) != event]
        native, receipt = load_laps(lake, domain="formula1", exclude_events=(identity(event),))
        blocks = windows(native)
        if not blocks or any(b["event_id"] == identity(event) for b in blocks):
            raise ValueError("Residual dynamics fold leaks evaluation race")
        print(f"Training {family} outside {event}: {len(blocks)} full-stint windows", flush=True)
        model = train(blocks, family)
        folder = output/family/event
        folder.mkdir(parents=True, exist_ok=True)
        checkpoint = folder/"dynamics.pt"
        torch.save(model.state_dict(), checkpoint)
        loaded = make_model(family)
        loaded.load_state_dict(torch.load(checkpoint, weights_only=True))
        loaded.eval()
        train_rows = [rows[i] for i in train_ids]
        test_rows = [rows[i] for i in test_ids]
        imagined_train = imagine(model, train_rows, family).mean(axis=0)
        imagined_test = imagine(model, test_rows, family)
        np.testing.assert_array_equal(imagined_test, imagine(loaded, test_rows, family))
        nested = {}
        for train_event in sorted({str(r["session"]) for r in train_rows}):
            others = [i for i in train_ids if str(rows[i]["session"]) != train_event]
            current = [i for i in train_ids if str(rows[i]["session"]) == train_event]
            fitted = fit([rows[i] for i in others], base[others])
            for i in current:
                nested[i] = forecast_laps(fitted, base[i].tolist(), rows[i]["current_prefix_s"])[0]
        train_baseline = np.asarray([nested[i] for i in train_ids])
        train_center = np.asarray([median(r["current_prefix_s"]) for r in train_rows])[:, None]
        x = np.concatenate((imagined_train, train_baseline-train_center), axis=1)
        y = np.asarray([r["current_target_s"] for r in train_rows])-train_baseline
        readout = residual_fit(x, y, training_weights(train_rows))
        test_baseline = np.asarray([frozen[i]["laps_s"] for i in test_ids])
        test_center = np.asarray([median(r["current_prefix_s"]) for r in test_rows])[:, None]
        z = np.concatenate((imagined_test.mean(axis=0), test_baseline-test_center), axis=1)
        projected = test_baseline+residual_predict(readout, z)
        joint_features = np.concatenate((imagined_test, np.broadcast_to(test_baseline-test_center, imagined_test.shape)), axis=2)
        joint = test_baseline+residual_predict(readout, joint_features)
        for i, pace in zip(test_ids, projected, strict=True):
            forecasts[i] = bounded(rows[i], pace)
        for position, i in enumerate(test_ids):
            r = rows[i]
            prefix = np.asarray(r["current_prefix_s"])
            sampled = prefix+np.clip(joint[:, position]-prefix, -2, 2)
            reference = np.asarray(r["reference_target_s"])
            contrasts = [median(reference)-np.median(sampled, axis=1), np.median(reference-sampled, axis=1)]
            calls = [float(np.mean([crossing(r[key], float(value)) for value in values]))
                     for key, values in zip(("prefix_s", "pairwise_prefix_s"), contrasts, strict=True)]
            probabilities.append({"index": i, "event": event, "crossover_probability": calls,
                                  "interval_80_s": np.quantile(sampled, [.1, .9], axis=0).tolist()})
        folds[event] = {"canonical_excluded_event": identity(event), "lake_sha256": receipt["content_sha256"],
                        "training_events": sorted({b["event_id"] for b in blocks}), "training_windows": len(blocks),
                        "training_laps": len(native), "checkpoint_sha256": file_sha256(checkpoint),
                        "readout": readout, "nested_baseline_exclusion": "OUTER_TEST_AND_EACH_TRAINING_CASE_RACE"}
    result = score_forecasts(rows, data["sources"], forecasts)
    return seal({"schema": "compound-residual-dynamics-"+family+"-v38", "dataset_sha256": data["content_sha256"],
                 "baseline_sha256": baseline["content_sha256"], "source_sha256_lf": canonical_file_sha(Path(__file__)),
                 "protocol_sha256_lf": canonical_file_sha(PROTOCOL), "dynamics_sha256_lf": canonical_file_sha(BASE/"apex_engine/src/apexsim/research/pace_dynamics.py"),
                 "result": result, "folds": folds, "audit": verified(result, data),
                 "prior_trajectory_diagnostics": probabilities,
                 "parameter_uncertainty_included": False,
                 "development_qualified": result["qualified"], "new_holdout_acquisition_allowed": result["qualified"],
                 "candidate_accepted": False, "production_promotion": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake", type=Path, required=True)
    parser.add_argument("--checkpoints", type=Path, default=BASE/".cache/r041-v38-checkpoints")
    parser.add_argument("--family", choices=("gru", "rssm"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, run(args.lake, args.checkpoints, args.family))
