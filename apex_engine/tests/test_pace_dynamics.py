from copy import deepcopy

import numpy as np
import pytest
import torch

from apexsim.research.pace_dynamics import arrays, imagine, make_model, windows


@pytest.mark.parametrize("family", ["gru", "rssm"])
def test_dynamics_imagination_is_invariant_to_hidden_targets_and_can_reload(family, tmp_path):
    torch.manual_seed(38)
    model = make_model(family).eval()
    row = {"current_prefix_s": [90., 90.1, 89.9], "ages": list(range(2, 14)), "compounds": ["HARD", "MEDIUM"],
           "current_target_s": [91., 91., 91.]}
    expected = imagine(model, [row], family, samples=4)
    changed = deepcopy(row)
    changed["current_target_s"] = [999.]*3
    np.testing.assert_array_equal(imagine(model, [changed], family, samples=4), expected)
    checkpoint = tmp_path/"model.pt"
    torch.save(model.state_dict(), checkpoint)
    other = make_model(family).eval()
    other.load_state_dict(torch.load(checkpoint, weights_only=True))
    np.testing.assert_array_equal(imagine(other, [row], family, samples=4), expected)
    assert expected.shape == (4 if family == "rssm" else 1, 1, 3)
    if family == "rssm":
        assert not np.array_equal(expected[0], expected[1])


def test_dynamics_windows_never_bridge_age_gaps_and_future_state_is_masked():
    laps = [{"event_id": "F1_2025_R01", "vehicle_id": "1", "stint_id": 1, "tyre_age_laps": age,
             "end_s": age*90., "pace_s": 90.+age*.01, "compound": "MEDIUM"} for age in range(1, 15)]
    assert len(windows(laps)) == 3
    assert not windows([r for r in laps if r["tyre_age_laps"] != 7])
    _, future = arrays([[90., 90., 90.]], [list(range(1, 13))], ["MEDIUM"])
    assert not future[:, :, 0].any()
    assert future.shape == (1, 9, 5)
    with pytest.raises(ValueError, match="gapped"):
        arrays([[90., 90., 90.]], [[1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13]], ["MEDIUM"])
