import json
from copy import deepcopy
from pathlib import Path
from runpy import run_path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_matched_observation_extractor_masks_every_later_value(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT/"research/scripts"))
    study = run_path(str(ROOT/"research/scripts/compound_predictability.py"))
    row = {"forecast_at_s": 270.0, "current_prefix_s": [90., 90.1, 90.2]}
    history = {"paces_s": [90+0.1*i for i in range(12)], "ends_s": [90.*(i+1) for i in range(12)]}
    for observed in (3, 5, 7, 9):
        expected = study["inputs"](row, history, observed)
        altered = deepcopy(history)
        altered["paces_s"][observed:] = [np.nan]*(12-observed)
        altered["ends_s"][observed:] = [np.nan]*(12-observed)
        assert study["inputs"](row, altered, observed) == expected
    assert study["inputs"](row, history, 3)[0] == [0, 0, 0]
    history["ends_s"][3] = 0
    with pytest.raises(ValueError):
        study["inputs"](row, history, 5)


def test_tcn_left_padding_does_not_mix_future_sequence_steps(monkeypatch):
    import torch

    monkeypatch.syspath_prepend(str(ROOT/"research/scripts"))
    study = run_path(str(ROOT/"research/scripts/compound_alternatives.py"))
    torch.manual_seed(41)
    block = study["CausalBlock"](4, 2).eval()
    x = torch.randn(2, 4, 10)
    changed = x.clone()
    changed[:, :, 5:] += 100
    torch.testing.assert_close(block(x)[:, :, :5], block(changed)[:, :, :5], rtol=0, atol=0)


def test_saved_matched_target_study_refits_without_qualifying_later_cutoffs(monkeypatch):
    from apexsim.research.evidence import check_seal, compare_numeric, read_json

    monkeypatch.syspath_prepend(str(ROOT/"research/scripts"))
    study = run_path(str(ROOT/"research/scripts/compound_predictability.py"))
    folder = ROOT/"docs/verification"
    saved = read_json(folder/"compound-v36-development.json")
    check_seal(saved)
    data, baseline, base = study["load_sources"]()
    histories = read_json(folder/"compound-v36-histories.json")
    replay = json.loads(json.dumps(study["study"](data, baseline, base, histories)))
    for n in ("3", "5", "7", "9"):
        for arm in ("ridge", "recent_persistence"):
            compare_numeric(replay["observed_lengths"][n][arm], saved["observed_lengths"][n][arm], atol=1e-9, rtol=1e-9)
        assert replay["observed_lengths"][n]["diagnostic_only"] == (n != "3")
    assert not replay["new_holdout_acquisition_allowed"]
    assert not replay["candidate_accepted"]


def test_alternative_forecasts_keep_held_out_races_out_of_fits_and_replay_gates(monkeypatch):
    from apexsim.research.evidence import check_seal, read_json

    monkeypatch.syspath_prepend(str(ROOT/"research/scripts"))
    study = run_path(str(ROOT/"research/scripts/compound_alternatives.py"))
    data, _, _ = study["load_sources"]()
    for name in ("tcn", "regimes"):
        saved = read_json(ROOT/f"docs/verification/compound-v37-{name}.json")
        check_seal(saved)
        assert saved["source_sha256_lf"] == study["canonical_file_sha"](ROOT/"research/scripts/compound_alternatives.py")
        for event, model in saved["models"].items():
            assert event not in model["training_events"]
            assert set(model["training_events"]) == {str(r["session"]) for r in data["cases"] if str(r["session"]) != event}
        checked = study["verified"](saved["result"], data)
        assert checked["forecasts"] == 393 and checked["event_labels"] == 48
        assert not checked["qualified"]
        assert not saved["new_holdout_acquisition_allowed"]


def test_chronos_covariates_are_completed_reference_observations(monkeypatch):
    from apexsim.research.evidence import read_json

    monkeypatch.syspath_prepend(str(ROOT/"research/scripts"))
    study = run_path(str(ROOT/"research/scripts/compound_chronos2.py"))
    row = read_json(ROOT/"docs/verification/compound-v24-cohort.json")["cases"][0]
    expected = study["causal_inputs"](row, True)
    changed = deepcopy(row)
    changed["current_target_s"] = [999., 999., 999.]
    changed["actual_s"] = 999.
    actual = study["causal_inputs"](changed, True)
    np.testing.assert_array_equal(actual["target"], expected["target"])
    np.testing.assert_array_equal(actual["future_covariates"]["completed_reference"], expected["future_covariates"]["completed_reference"])
    assert len(expected["future_covariates"]["completed_reference"]) == 9
    changed["reference_history"][-1]["end_s"] = row["forecast_at_s"]+1
    with pytest.raises(ValueError, match="cutoff"):
        study["causal_inputs"](changed, True)


def test_saved_chronos_forecasts_replay_original_gate_without_qualifying_contamination(monkeypatch):
    from apexsim.research.evidence import check_seal, read_json

    monkeypatch.syspath_prepend(str(ROOT/"research/scripts"))
    study = run_path(str(ROOT/"research/scripts/compound_chronos2.py"))
    data, _, _ = study["load_sources"]()
    for arm in ("multivariate", "reference"):
        saved = read_json(ROOT/f"docs/verification/compound-v37-chronos-{arm}.json")
        check_seal(saved)
        assert saved["source_sha256_lf"] == study["canonical_file_sha"](ROOT/"research/scripts/compound_chronos2.py")
        assert study["verified"](saved["result"], data)["forecasts"] == 393
        assert not saved["pretraining_outcome_exclusion_verified"]
        assert saved["diagnostic_only"]
        assert not saved["new_holdout_acquisition_allowed"]
