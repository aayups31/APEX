from pathlib import Path
from runpy import run_path

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from apexsim.research.thermal_memory import STEP, heat_response, summarize
from apexsim.research.tyre_thermal import DEFAULT_PARAMETERS


def test_heat_response_agrees_with_independent_ode_and_initial_state_sensitivity():
    speed = 40 + 10 * np.sin(np.arange(241) * 0.07)
    power, expected = heat_response(speed)
    p = DEFAULT_PARAMETERS
    state = np.zeros(2)
    for i in range(1, len(speed)):
        def derivative(t, x, forcing=power[i - 1]):
            transfer = p.coupling_w_k * (x[0] - x[1])
            return [
                (forcing - transfer - p.road_w_k * x[0]) / p.tread_capacity_j_k,
                (transfer - p.air_w_k * x[1]) / p.carcass_capacity_j_k,
            ]
        ode = solve_ivp(derivative, (0, STEP), state, rtol=1e-11, atol=1e-12)
        state = ode.y[:, -1]
        np.testing.assert_allclose(state, expected[i], atol=1e-9, rtol=1e-10)
    _, hotter = heat_response(speed, (20, 20))
    _, colder = heat_response(speed, (-20, -20))
    obs = summarize(np.column_stack((np.arange(len(speed)) * STEP, speed)), 0, 120)
    assert obs["supported"]
    np.testing.assert_allclose(obs["initial_20k_half_width_k"], (hotter[-1] - colder[-1]) / 2)
    np.testing.assert_allclose((hotter + colder) / 2, expected, atol=1e-12)


def test_thermal_memory_uses_no_future_samples_or_forcing():
    time = np.arange(801) * 0.25
    speed = 50 + np.sin(time)
    samples = np.column_stack((time, speed))
    prefix = summarize(samples[time <= 120], 0, 120)
    samples[time > 120, 1] = 119
    assert summarize(samples, 0, 120) == prefix
    _, short = heat_response(speed[:200])
    _, long = heat_response(np.r_[speed[:200], np.full(50, 119)])
    np.testing.assert_array_equal(short, long[:200])
    _, changed = heat_response(np.r_[speed[:199], 119])
    # The last observed speed has not heated the tyre before it is observed.
    np.testing.assert_array_equal(short[-1], changed[-1])


def test_thermal_memory_gaps_reset_unknown_state_and_unsupported_stays_masked():
    time = np.arange(401) * STEP
    speed = 60 + 5 * np.sin(time)
    samples = np.column_stack((time, speed))
    samples[180:190, 1] = np.nan
    result = summarize(samples, 0, 200)
    suffix = summarize(samples[190:], 95, 200)
    assert result["supported"] and result["trailing_supported_s"] == 105
    assert result["memory"] == suffix["memory"]
    late_gap = samples.copy()
    late_gap[350, 1] = np.nan
    unsupported = summarize(late_gap, 0, 200)
    assert not unsupported["supported"]
    assert unsupported["memory"] == [0.0] * 6
    assert unsupported["initial_20k_half_width_k"] is None
    assert unsupported["exposure"][:2] == [0.0, 0.0]
    assert not summarize(np.empty((0, 2)), 0, 200)["supported"]
    with pytest.raises(ValueError, match="ordered"):
        summarize(np.array([[1, 20], [1, 30]]), 0, 200)


def test_thermal_memory_receipts_reject_forecast_clock_and_source_changes(monkeypatch):
    from apexsim.research.evidence import seal

    root = Path(__file__).resolve().parents[2]
    scripts = root / "research/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    study = run_path(str(scripts / "compound_thermal_memory.py"))
    row = {
        "forecast_at_s": 990.0,
        "current_history": [{"end_s": t} for t in (810, 900, 990)],
        "reference_history": [{"end_s": t} for t in (90, 180, 270, 360, 450, 540)],
    }
    data = seal({"cases": [row]})
    groups = [summarize(np.empty((0, 2)), end - 270, end) for end in (990, 270, 540)]
    observed = {
        "dataset_sha256": data["content_sha256"],
        "protocol_sha256_lf": study["canonical_file_sha"](study["PROTOCOL"]),
        "observer_sha256_lf": study["canonical_file_sha"](study["OBSERVER"]),
        "source_sha256_lf": study["canonical_file_sha"](scripts / "compound_thermal_memory.py"),
        "histories": [groups],
    }
    a, b = study["matrices"](data, [[1.0]], seal(observed))
    assert (len(a[0]), len(b[0])) == (16, 34)
    groups[0]["end_s"] = 991
    with pytest.raises(ValueError, match="cutoff"):
        study["matrices"](data, [[1.0]], seal(observed))
    observed["dataset_sha256"] = "changed"
    with pytest.raises(ValueError, match="changed"):
        study["matrices"](data, [[1.0]], seal(observed))
