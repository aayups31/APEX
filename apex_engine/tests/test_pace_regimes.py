from itertools import product

import numpy as np
import pytest

from apexsim.research.pace_regimes import fit, forecast, messages


def test_regime_likelihood_and_forecast_match_enumerated_latent_paths():
    model = {"initial": [0.6, 0.4], "means": [-0.2, 0.3], "variance": [0.04, 0.09],
             "transition": [[0.8, 0.2], [0.1, 0.9]]}
    observations = [0.1, -0.1]
    likelihood, gamma, xi = messages(observations, model)
    masses = []
    for states in product(range(2), repeat=2):
        a, b = states
        weight = model["initial"][a]*model["transition"][a][b]
        for state, y in zip(states, observations, strict=True):
            var = model["variance"][state]
            weight *= np.exp(-0.5*(y-model["means"][state])**2/var)/np.sqrt(2*np.pi*var)
        masses.append((states, weight))
    normalizer = sum(w for _, w in masses)
    assert np.exp(likelihood) == pytest.approx(normalizer)
    for j in range(2):
        assert gamma[-1, j] == pytest.approx(sum(w for states, w in masses if states[-1] == j)/normalizer)
    assert xi.sum() == pytest.approx(1)
    prefix = [90, 90.1, 90]
    prediction, posterior = forecast(prefix, model, 2)
    expected = 0
    for first, second in product(range(2), repeat=2):
        probability = sum(posterior[s]*model["transition"][s][first] for s in range(2))*model["transition"][first][second]
        expected += probability*(prefix[-1]+model["means"][first]+model["means"][second])
    assert prediction[-1] == pytest.approx(expected)


def test_regime_fit_is_finite_and_handles_constant_sequences():
    model = fit([np.zeros(11), np.full(11, 0.1)])
    np.testing.assert_allclose(np.sum(model["transition"], axis=1), 1)
    assert min(model["variance"]) >= 0.01
    assert np.isfinite(forecast([90, 90, 90], model)[0]).all()
    with pytest.raises(ValueError):
        messages([np.nan], model)


def test_batched_em_matches_independent_sequence_messages():
    sequences = [np.array([-.1, .2, .05]), np.array([.3, -.2, .1])]
    all_values = np.concatenate(sequences)
    initial = {"means": np.quantile(all_values, [.2, .5, .8]).tolist(),
               "variance": [max(.01, all_values.var())]*3, "initial": [1/3]*3,
               "transition": (np.eye(3)*.7+np.full((3, 3), .1)).tolist()}
    records = [messages(y, initial) for y in sequences]
    initial_counts = 1+sum((g[0] for _, g, _ in records), start=np.zeros(3))
    transition_counts = 1+sum((xi for _, _, xi in records), start=np.zeros((3, 3)))
    weights = sum((g.sum(axis=0) for _, g, _ in records), start=np.zeros(3))
    total = sum(((g*y[:, None]).sum(axis=0) for y, (_, g, _) in zip(sequences, records, strict=True)), start=np.zeros(3))
    squares = sum(((g*y[:, None]**2).sum(axis=0) for y, (_, g, _) in zip(sequences, records, strict=True)), start=np.zeros(3))
    model = fit(sequences, steps=1)
    np.testing.assert_allclose(model["initial"], initial_counts/initial_counts.sum())
    np.testing.assert_allclose(model["transition"], transition_counts/transition_counts.sum(axis=1, keepdims=True))
    np.testing.assert_allclose(model["means"], total/weights)
    np.testing.assert_allclose(model["variance"], np.maximum(.01, squares/weights-(total/weights)**2))
