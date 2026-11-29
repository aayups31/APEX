"""Causal lap-sequence adapters for compact GRU and Gaussian RSSM research."""

from collections import Counter, defaultdict
from itertools import pairwise

import numpy as np
import torch

from apexsim.models.gru_world_model import GRUWorldModel
from apexsim.models.rssm import RSSMWorldModel

COMPOUNDS = ("HARD", "MEDIUM", "SOFT")


def windows(laps):
    stints = defaultdict(list)
    for row in laps:
        stints[row["event_id"], row["vehicle_id"], row["stint_id"]].append(row)
    result = []
    for key, rows in sorted(stints.items()):
        rows.sort(key=lambda row: row["tyre_age_laps"])
        if len({r["tyre_age_laps"] for r in rows}) != len(rows):
            raise ValueError("Duplicate age in dynamics training stint")
        for begin in range(len(rows)-11):
            block = rows[begin:begin+12]
            if any(b["tyre_age_laps"] != a["tyre_age_laps"]+1 for a, b in pairwise(block)):
                continue
            if any(b["end_s"] <= a["end_s"] for a, b in pairwise(block)):
                raise ValueError("Nonmonotone dynamics clock")
            if len({r["compound"] for r in block}) != 1:
                raise ValueError("Compound changes inside dynamics stint")
            result.append({"event_id": key[0], "vehicle_id": key[1], "stint_id": key[2],
                           "ages": [r["tyre_age_laps"] for r in block],
                           "pace_s": [r["pace_s"] for r in block], "compound": block[0]["compound"]})
    return result


def weights(blocks):
    by_event = defaultdict(set)
    count = Counter()
    for b in blocks:
        key = b["event_id"], b["vehicle_id"], b["stint_id"]
        by_event[key[0]].add(key)
        count[key] += 1
    w = np.asarray([1/(len(by_event[b["event_id"]])*count[b["event_id"], b["vehicle_id"], b["stint_id"]]) for b in blocks])
    return w/w.sum()


def arrays(paces, ages, compounds):
    """Future state slots are zero; only deterministic age/compound are known."""
    paces, ages = np.asarray(paces, dtype=np.float32), np.asarray(ages, dtype=np.float32)
    if paces.ndim != 2 or paces.shape[1] != 3 or ages.shape != (len(paces), 12):
        raise ValueError("Dynamics inference needs three observed laps and twelve age coordinates")
    if not np.isfinite(paces).all() or not np.isfinite(ages).all() or not np.all(np.diff(ages, axis=1)==1):
        raise ValueError("Nonfinite pace or gapped ages in dynamics inputs")
    identity = np.asarray([[float(c==label) for label in COMPOUNDS] for c in compounds], dtype=np.float32)
    if not np.all(identity.sum(axis=1)==1):
        raise ValueError("Unknown dynamics compound")
    context = np.concatenate((ages[:, :, None]/40, np.repeat(identity[:, None, :], 12, axis=1)), axis=2)
    center = np.median(paces, axis=1)
    history = np.concatenate(((paces-center[:, None])[:, :, None], context[:, :3]), axis=2)
    future = np.concatenate((np.zeros((len(paces), 9, 1), dtype=np.float32), context[:, 3:]), axis=2)
    return torch.tensor(history), torch.tensor(future)


def make_model(family):
    if family == "rssm":
        return RSSMWorldModel(5, 1, hidden_dim=32, latent_dim=8)
    if family == "gru":
        return GRUWorldModel(5, 1, hidden_dim=32)
    raise ValueError("Unknown pace dynamics family")


def train(blocks, family, epochs=100):
    torch.manual_seed(38041)
    model = make_model(family)
    observed = [b["pace_s"][:3] for b in blocks]
    h, future = arrays(observed, [b["ages"] for b in blocks], [b["compound"] for b in blocks])
    center = np.median(observed, axis=1)
    target = torch.tensor((np.asarray([b["pace_s"][3:] for b in blocks])-center[:, None])[:, :, None], dtype=torch.float32)
    w = torch.tensor(weights(blocks), dtype=torch.float32)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=.0001)
    for epoch in range(epochs):
        optimizer.zero_grad()
        if family == "rssm":
            reconstruction, kl = model(h, future, target)
            imagined, _ = model(h, future)
            loss = ((reconstruction-target).square().mean(axis=(1, 2))*w).sum()+.01*kl
            loss = loss+.1*((imagined-target).square().mean(axis=(1, 2))*w).sum()
        else:
            loss = ((model(h, future)-target).square().mean(axis=(1, 2))*w).sum()
        if not torch.isfinite(loss):
            raise ValueError("Nonfinite pace dynamics training loss")
        loss.backward()
        optimizer.step()
        if epoch in (0, epochs-1):
            print(f"{family} dynamics epoch {epoch+1}: {float(loss.detach()):.6f}", flush=True)
    model.eval()
    return model


def imagine(model, rows, family, samples=128, seed=38042):
    """Only prefix paces, target age coordinates and compound enter inference."""
    h, future = arrays([r["current_prefix_s"] for r in rows], [r["ages"] for r in rows], [r["compounds"][1] for r in rows])
    torch.manual_seed(seed)
    draws = []
    with torch.no_grad():
        for _ in range(samples if family == "rssm" else 1):
            prediction = model(h, future)
            if family == "rssm":
                prediction = prediction[0]
            draws.append(prediction[:, -3:, 0].numpy())
    return np.asarray(draws)
