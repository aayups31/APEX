"""Small Gaussian-increment HMM for numerical pace regimes, with no intention labels."""

import numpy as np
from scipy.special import logsumexp


def messages(values, model):
    y = np.asarray(values, dtype=float)
    if y.ndim != 1 or not len(y) or not np.isfinite(y).all():
        raise ValueError("Pace regimes require finite observed increments")
    means, variance = np.asarray(model["means"]), np.asarray(model["variance"])
    log_a = np.log(model["transition"])
    emission = -0.5 * (np.log(2 * np.pi * variance) + (y[:, None] - means)**2 / variance)
    forward = np.empty_like(emission)
    forward[0] = np.log(model["initial"]) + emission[0]
    for t in range(1, len(y)):
        forward[t] = emission[t] + logsumexp(forward[t-1, :, None] + log_a, axis=0)
    likelihood = logsumexp(forward[-1])
    backward = np.zeros_like(emission)
    for t in range(len(y)-2, -1, -1):
        backward[t] = logsumexp(log_a + emission[t+1] + backward[t+1], axis=1)
    gamma = np.exp(forward + backward - likelihood)
    xi = sum((np.exp(forward[t, :, None] + log_a + emission[t+1] + backward[t+1] - likelihood)
              for t in range(len(y)-1)), start=np.zeros_like(log_a))
    return float(likelihood), gamma, xi


def fit(sequences, steps=30):
    sequences = [np.asarray(v, dtype=float) for v in sequences]
    values = np.concatenate(sequences)
    if len({len(v) for v in sequences}) != 1 or not np.isfinite(values).all():
        raise ValueError("Training regime blocks must have equal finite lengths")
    batch = np.stack(sequences)
    means = np.quantile(values, [0.2, 0.5, 0.8])
    variance = np.full(3, max(0.01, values.var()))
    model = {"means": means.tolist(), "variance": variance.tolist(),
             "initial": [1/3]*3, "transition": (np.eye(3)*0.7 + np.full((3, 3), 0.1)).tolist()}
    for _ in range(steps):
        variance = np.asarray(model["variance"])
        log_a = np.log(model["transition"])
        emission = -0.5*(np.log(2*np.pi*variance)+(batch[:, :, None]-model["means"])**2/variance)
        forward = np.empty_like(emission)
        forward[:, 0] = np.log(model["initial"])+emission[:, 0]
        for t in range(1, batch.shape[1]):
            forward[:, t] = emission[:, t]+logsumexp(forward[:, t-1, :, None]+log_a, axis=1)
        likelihood = logsumexp(forward[:, -1], axis=1)
        backward = np.zeros_like(emission)
        for t in range(batch.shape[1]-2, -1, -1):
            backward[:, t] = logsumexp(log_a+emission[:, t+1, None, :]+backward[:, t+1, None, :], axis=2)
        gamma = np.exp(forward+backward-likelihood[:, None, None])
        initial = 1+gamma[:, 0].sum(axis=0)
        transitions = 1+sum((np.exp(forward[:, t, :, None]+log_a+emission[:, t+1, None, :]
                                    +backward[:, t+1, None, :]-likelihood[:, None, None]).sum(axis=0)
                            for t in range(batch.shape[1]-1)), start=np.zeros((3, 3)))
        weight = gamma.sum(axis=(0, 1))
        total = (gamma*batch[:, :, None]).sum(axis=(0, 1))
        square = (gamma*batch[:, :, None]**2).sum(axis=(0, 1))
        means = total / weight
        model = {"means": means.tolist(), "variance": np.maximum(0.01, square/weight - means**2).tolist(),
                 "initial": (initial/initial.sum()).tolist(),
                 "transition": (transitions/transitions.sum(axis=1, keepdims=True)).tolist()}
    return model


def forecast(prefix, model, horizon=9):
    prefix = np.asarray(prefix, dtype=float)
    if len(prefix) < 2:
        raise ValueError("Pace regime inference needs observed lap changes")
    _, posterior, _ = messages(np.diff(prefix), model)
    state = posterior[-1]
    level = prefix[-1]
    result = []
    for _ in range(horizon):
        state = state @ model["transition"]
        level += state @ model["means"]
        result.append(float(level))
    return result, posterior[-1].tolist()
