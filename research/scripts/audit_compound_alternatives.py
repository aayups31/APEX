"""Supplemental uncertainty and gate sensitivity for frozen R041 alternative forecasts."""

import argparse
from pathlib import Path
from statistics import median

import numpy as np
from apexsim.provenance import write_manifest
from apexsim.research.compound_readiness import crossing
from apexsim.research.evidence import check_seal, read_json, seal
from apexsim.research.pace_regimes import messages
from compound_sector_traffic import load_sources
from confirm_compound_multiseason import canonical_file_sha


def uncertainty(rows, models):
    """Sample paired future trajectories, preserving within-path lap dependence."""
    rng = np.random.default_rng(37041)
    result = []
    for i, row in enumerate(rows):
        model = models[str(row["session"])]
        if str(row["session"]) in model["training_events"]:
            raise ValueError("Held-out race entered regime calibration")
        _, posterior, _ = messages(np.diff(row["current_prefix_s"]), model)
        states = rng.choice(3, size=1024, p=posterior[-1])
        levels = np.full(1024, row["current_prefix_s"][-1])
        paths = []
        for _ in range(9):
            probs = np.asarray(model["transition"])[states]
            states = np.sum(rng.random((1024, 1)) > probs.cumsum(axis=1), axis=1)
            levels = levels+rng.normal(np.asarray(model["means"])[states], np.sqrt(np.asarray(model["variance"])[states]))
            paths.append(levels.copy())
        paces = np.asarray(paths[-3:]).T
        prefix = np.asarray(row["current_prefix_s"])
        paces = prefix+np.clip(paces-prefix, -2, 2)
        reference = np.asarray(row["reference_target_s"])
        contrasts = [median(reference)-np.median(paces, axis=1), np.median(reference-paces, axis=1)]
        probabilities = [float(np.mean([crossing(row[key], float(v)) for v in values]))
                         for key, values in zip(("prefix_s", "pairwise_prefix_s"), contrasts, strict=True)]
        bounds = np.quantile(paces, [.1, .9], axis=0)
        actual = np.asarray(row["current_target_s"])
        result.append({"index": i, "event": str(row["session"]), "crossover_probability": probabilities,
                       "interval_80_s": bounds.tolist(), "covered_laps": ((actual>=bounds[0]) & (actual<=bounds[1])).tolist()})
    return result


def margin_scores(rows, predictions, margin):
    errors = []
    for p in predictions:
        r = rows[p["index"]]
        for j, (start, target) in enumerate((("prefix_s", "actual_s"), ("pairwise_prefix_s", "pairwise_actual_s"))):
            actual, called = crossing(r[start], r[target], margin), crossing(r[start], p["contrasts_s"][j], margin)
            errors.append((actual, called))
    return {"observed": sum(a for a, _ in errors), "predicted": sum(p for _, p in errors),
            "matched": sum(a and p for a, p in errors), "errors": sum(a != p for a, p in errors)}


def run(tcn, regimes):
    data, baseline, _ = load_sources()
    for doc in (tcn, regimes):
        check_seal(doc)
        if doc["dataset_sha256"] != data["content_sha256"]:
            raise ValueError("Alternative audit cohort mismatch")
    rows = data["cases"]
    arms = {"baseline": baseline["results"]["nomination_practice_ridge"], "tcn": tcn["result"], "regimes": regimes["result"]}
    event_errors = {}
    for name, arm in arms.items():
        event_errors[name] = {f["event"]: np.mean([m["mae_s"] for m in f["labels"]]) for f in arm["folds"] if f["cases"]}
    differences = np.asarray([event_errors["tcn"][e]-v for e, v in event_errors["baseline"].items()])
    rng = np.random.default_rng(37042)
    bootstrap = np.mean(rng.choice(differences, size=(10000, len(differences))), axis=1)
    sampled = uncertainty(rows, regimes["models"])
    observations, probabilities, prevalence = [], [], []
    for s in sampled:
        r = rows[s["index"]]
        observations.extend([crossing(r["prefix_s"], r["actual_s"]), crossing(r["pairwise_prefix_s"], r["pairwise_actual_s"])])
        probabilities.extend(s["crossover_probability"])
        training = [row for row in rows if str(row["session"]) != s["event"]]
        prevalence.extend([float(np.mean([crossing(row[a], row[b]) for row in training]))
                           for a, b in (("prefix_s", "actual_s"), ("pairwise_prefix_s", "pairwise_actual_s"))])
    y, p = np.asarray(observations), np.asarray(probabilities)
    bins = []
    for low, high in ((0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.00001)):
        keep = (p>=low) & (p<high)
        bins.append({"range": [low, min(high, 1)], "count": int(keep.sum()),
                     "mean_probability": float(p[keep].mean()) if keep.any() else None,
                     "observed_frequency": float(y[keep].mean()) if keep.any() else None})
    return seal({"schema": "compound-alternatives-diagnostics-v37", "source_sha256_lf": canonical_file_sha(Path(__file__)),
                 "tcn_sha256": tcn["content_sha256"], "regimes_sha256": regimes["content_sha256"],
                 "posthoc_diagnostic_only": True,
                 "tcn_minus_baseline_macro_mae_s": float(differences.mean()),
                 "race_resampled_95_interval_s": np.quantile(bootstrap, [.025, .975]).tolist(),
                 "tcn_lower_mae_races": int((differences<0).sum()),
                 "margins": {name: {str(m): margin_scores(rows, arm["predictions"], m) for m in (.05, .15, .3)} for name, arm in arms.items()},
                 "regime_probability_brier": float(np.mean((p-y)**2)),
                 "always_no_crossover_brier": float(y.mean()),
                 "race_excluded_prevalence_brier": float(np.mean((np.asarray(prevalence)-y)**2)),
                 "regime_marginal_80_interval_coverage": float(np.mean([v for s in sampled for v in s["covered_laps"]])),
                 "regime_calibration_bins": bins, "regime_predictions": sampled,
                 "parameter_uncertainty_included": False,
                 "r041_closed": False, "gate_changed": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tcn", type=Path, required=True)
    parser.add_argument("--regimes", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, run(read_json(args.tcn), read_json(args.regimes)))
