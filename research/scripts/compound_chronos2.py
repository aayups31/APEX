"""Contamination-unverified, pinned Chronos-2 diagnostic on R041's original cutoff."""

import argparse
from importlib.metadata import version
from pathlib import Path
from statistics import median

import numpy as np
import torch
from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.evidence import seal
from compound_alternatives import bounded
from compound_predictability import verified
from compound_sector_traffic import load_sources
from confirm_compound_multiseason import canonical_file_sha
from diagnose_compound_line import score_forecasts
from prepare_compound_pit_exit import BASE

REVISION = "29ec3766d36d6f73f0696f85560a422f50e8498c"
PROTOCOL = BASE / "research/protocols/COMPOUND_ALTERNATIVES_V37.md"


def causal_inputs(row, completed_reference_covariate=False):
    """All three aligned tyre-age series are already observed at the cutoff."""
    if any(p["end_s"] > row["forecast_at_s"] for p in row["reference_history"]):
        raise ValueError("Reference observation after original forecast cutoff")
    center = median(row["current_prefix_s"])
    if completed_reference_covariate:
        reference = np.asarray([p["pace_s"] for p in row["reference_history"]], dtype=np.float32)-center
        return {"target": np.asarray(row["current_prefix_s"], dtype=np.float32)-center,
                "past_covariates": {"completed_reference": reference[:3]},
                "future_covariates": {"completed_reference": reference[3:]}}
    return np.asarray([row["current_prefix_s"],
                       [p["pace_s"] for p in row["reference_history"][:3]],
                       row["reference_target_s"]], dtype=np.float32)-center


def run(model_root, reference_covariate=False):
    from chronos import Chronos2Pipeline

    data, baseline, _ = load_sources()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if version("chronos-forecasting") != "2.2.2":
        raise ValueError("Chronos runtime version differs from registered recipe")
    files = {name: file_sha256(model_root/name) for name in ("config.json", "model.safetensors")}
    if ((model_root/"model.safetensors").stat().st_size != 477930472
            or files["model.safetensors"] != "ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42"):
        raise ValueError("Chronos weights differ from pinned publisher size or SHA-256")
    pipe = Chronos2Pipeline.from_pretrained(str(model_root), device_map="cpu", torch_dtype=torch.float32,
                                          trust_remote_code=False, local_files_only=True)
    quantiles = pipe.quantiles
    indexes = [int(np.argmin(np.abs(np.asarray(quantiles)-q))) for q in (.1, .5, .9)]
    if not np.allclose([quantiles[i] for i in indexes], [.1, .5, .9]):
        raise ValueError("Registered quantile levels are unavailable")
    forecasts, intervals = {}, []
    rows = data["cases"]
    for begin in range(0, len(rows), 16):
        batch = rows[begin:begin+16]
        inputs = [causal_inputs(row, reference_covariate) for row in batch]
        predictions = pipe.predict(inputs, prediction_length=9, batch_size=48, cross_learning=False)
        for j, (row, prediction) in enumerate(zip(batch, predictions, strict=True)):
            center = median(row["current_prefix_s"])
            values = prediction[0, indexes, -3:].cpu().numpy()+center
            if values.shape != (3, 3) or not np.isfinite(values).all():
                raise ValueError("Invalid Chronos output")
            i = begin+j
            forecasts[i] = bounded(row, values[1])
            prefix = np.asarray(row["current_prefix_s"])
            bands = prefix+np.clip(values[[0, 2]]-prefix, -2, 2)
            target = np.asarray(row["current_target_s"])
            intervals.append({"index": i, "lower_s": bands[0].tolist(), "upper_s": bands[1].tolist(),
                              "covered": ((target>=bands[0]) & (target<=bands[1])).tolist()})
        print(f"Chronos original-cutoff forecasts: {min(begin+16, len(rows))}/{len(rows)}", flush=True)
    result = score_forecasts(rows, data["sources"], forecasts)
    return seal({"schema": "compound-chronos2-diagnostic-v37", "dataset_sha256": data["content_sha256"],
                 "baseline_sha256": baseline["content_sha256"], "model_id": "amazon/chronos-2", "model_revision": REVISION,
                 "model_files_sha256": files, "chronos_version": version("chronos-forecasting"),
                 "arm": "completed_reference_covariate" if reference_covariate else "three_series",
                 "transformers_version": version("transformers"), "torch_version": torch.__version__,
                 "source_sha256_lf": canonical_file_sha(Path(__file__)), "protocol_sha256_lf": canonical_file_sha(PROTOCOL),
                 "reference_addendum_sha256_lf": canonical_file_sha(PROTOCOL.with_name("COMPOUND_CHRONOS_REFERENCE_V37.md")),
                 "result": result, "audit": verified(result, data), "intervals": intervals,
                 "marginal_80_interval_coverage": float(np.mean([v for row in intervals for v in row["covered"]])),
                 "pretraining_outcome_exclusion_verified": False, "diagnostic_only": True,
                 "development_scoring_qualified": result["qualified"], "new_holdout_acquisition_allowed": False,
                 "candidate_accepted": False, "production_promotion": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-covariate", action="store_true")
    args = parser.parse_args()
    write_manifest(args.output, run(args.model, args.reference_covariate))
