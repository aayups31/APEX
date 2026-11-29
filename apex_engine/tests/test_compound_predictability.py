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
