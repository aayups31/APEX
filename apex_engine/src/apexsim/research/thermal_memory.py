"""Causal longitudinal heat-response features with explicit unknown initialization."""

from functools import lru_cache
from math import isfinite

import numpy as np
from scipy.linalg import expm

from apexsim.research.tyre_thermal import DEFAULT_PARAMETERS

STEP = 0.5


@lru_cache(maxsize=1)
def transition():
    """Exact fixed-step response to one constant tread-power input in watts."""
    p = DEFAULT_PARAMETERS
    generator = np.zeros((3, 3))
    generator[:2, :2] = [
        [-(p.coupling_w_k + p.road_w_k) / p.tread_capacity_j_k,
         p.coupling_w_k / p.tread_capacity_j_k],
        [p.coupling_w_k / p.carcass_capacity_j_k,
         -(p.coupling_w_k + p.air_w_k) / p.carcass_capacity_j_k],
    ]
    generator[0, 2] = 1 / p.tread_capacity_j_k
    matrix = expm(generator * STEP)
    matrix.setflags(write=False)
    return matrix


def heat_response(speed, initial_delta=(0.0, 0.0)):
    """Temperature deltas from a forcing proxy, with previous-frame input only.

    This is not an estimate of measured tyre temperature. A shared 298.15 K
    boundary cancels in these linear response coordinates.
    """
    speed = np.asarray(speed, dtype=float)
    initial = np.asarray(initial_delta, dtype=float)
    if (
        speed.ndim != 1 or not len(speed) or not np.isfinite(speed).all()
        or np.any((speed < 0) | (speed > 120))
        or initial.shape != (2,) or not np.isfinite(initial).all()
    ):
        raise ValueError("Invalid thermal-memory speed or initial state")
    acceleration = np.clip(np.diff(speed, prepend=speed[0]) / STEP, -30, 30)
    power = 30 * speed * np.abs(acceleration)
    matrix = transition()
    state = np.empty((len(speed), 2))
    state[0] = initial
    for i in range(1, len(speed)):
        state[i] = matrix[:2, :2] @ state[i - 1] + matrix[:2, 2] * power[i - 1]
    return power, state


def summarize(samples, start, end):
    """Describe only supported history inside a single known three-lap group."""
    samples = np.asarray(samples, dtype=float)
    if not all(isfinite(t) for t in (start, end)) or start >= end:
        raise ValueError("Invalid thermal-memory group clocks")
    if (
        samples.ndim != 2 or samples.shape[1] != 2
        or not np.isfinite(samples[:, 0]).all()
        or np.any(np.diff(samples[:, 0]) <= 0)
    ):
        raise ValueError("Thermal-memory sample clock must be strictly ordered")
    grid = start + np.arange(int(np.floor((end - start) / STEP)) + 1) * STEP
    latest = np.searchsorted(samples[:, 0], grid, side="right") - 1
    speed = np.full(len(grid), np.nan)
    available = latest >= 0
    if len(samples):
        selected = latest[available]
        age = grid[available] - samples[selected, 0]
        within = (age <= 1.0) & (samples[selected, 0] >= start)
        speed[available] = np.where(within, samples[selected, 1], np.nan)
    valid = np.isfinite(speed) & (speed >= 0) & (speed <= 120)
    coverage = float(valid.mean())
    missing = np.flatnonzero(~valid)
    begin = int(missing[-1] + 1) if len(missing) else 0
    tail = speed[begin:]
    elapsed = max(0, len(tail) - 1) * STEP
    supported = elapsed >= 60 and coverage >= 0.9
    result = {
        "start_s": float(start), "end_s": float(end),
        "coverage": coverage, "trailing_supported_s": elapsed,
        "supported": bool(supported),
        "exposure": [0.0, 0.0, elapsed / 300, coverage, float(supported)],
        "memory": [0.0] * 6,
        "initial_20k_half_width_k": None,
    }
    if not supported:
        return result
    power, states = heat_response(tail)
    lag = int(30 / STEP)
    sensitivity = np.linalg.matrix_power(transition()[:2, :2], len(tail) - 1) @ [20.0, 20.0]
    result["exposure"][:2] = [float(power.mean()) / 1000, float(power[-lag:].mean()) / 1000]
    result["memory"] = (np.r_[states[-1], states[-1] - states[-1 - lag], sensitivity] / 10).tolist()
    result["initial_20k_half_width_k"] = sensitivity.tolist()
    return result
