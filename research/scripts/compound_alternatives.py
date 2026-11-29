"""Whole-race TCN and numerical pace-regime forecasts for R041."""

import argparse
from pathlib import Path
from statistics import median

import numpy as np
import torch
from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.compound_bounded import training_weights
from apexsim.research.evidence import check_seal, read_json, seal
from apexsim.research.pace_regimes import fit as fit_regimes
from apexsim.research.pace_regimes import forecast as regime_forecast
from audit_compound_outlap_support import EVENTS
from compound_predictability import verified
from compound_sector_traffic import load_sources
from confirm_compound_multiseason import canonical_file_sha
from diagnose_compound_line import score_forecasts
from prepare_compound_pit_exit import BASE
from torch import nn
from torch.nn import functional as F

PROTOCOL = BASE / "research/protocols/COMPOUND_ALTERNATIVES_V37.md"


class CausalBlock(nn.Module):
    def __init__(self, width, dilation):
        super().__init__()
        self.dilation = dilation
        self.conv = nn.Conv1d(width, width, 3, dilation=dilation)
        self.norm = nn.LayerNorm(width)
        self.dropout = nn.Dropout(0.1)

    def forward(self, x):
        x = self.conv(F.pad(x, (2*self.dilation, 0)))
        return self.dropout(F.gelu(self.norm(x.transpose(1, 2)))).transpose(1, 2)


class PaceTCN(nn.Module):
    def __init__(self, metadata_size):
        super().__init__()
        self.project = nn.Conv1d(4, 32, 1)
        self.blocks = nn.ModuleList([nn.Sequential(CausalBlock(32, d), CausalBlock(32, d)) for d in (1, 2)])
        self.head = nn.Linear(32+metadata_size, 3)

    def forward(self, sequence, metadata):
        x = self.project(sequence)
        for block in self.blocks:
            x = x + block(x)
        return self.head(torch.cat((x[:, :, -1], metadata), dim=1))


def sequences(rows):
    return np.asarray([[
        np.asarray(r["current_prefix_s"]) - median(r["current_prefix_s"]),
        np.asarray([p["pace_s"] for p in r["reference_history"][:3]]) - median(r["current_prefix_s"]),
        np.asarray(r["reference_target_s"]) - median(r["current_prefix_s"]),
        np.asarray(r["ages"][:3])/40,
    ] for r in rows], dtype=np.float32)


def bounded(row, projected):
    prefix = np.asarray(row["current_prefix_s"])
    raw = np.asarray(projected)-prefix
    return (prefix+np.clip(raw, -2, 2)).tolist(), int(np.count_nonzero(np.abs(raw)>2))


def train_tcn(rows, metadata, train, test, seed, folder):
    torch.manual_seed(seed)
    x = sequences(rows)
    meta = np.asarray(metadata, dtype=np.float32)
    weights = training_weights([rows[i] for i in train])
    center = np.average(meta[train], axis=0, weights=weights)
    scale = np.sqrt(np.average((meta[train]-center)**2, axis=0, weights=weights))
    scale[np.ptp(meta[train], axis=0)==0] = 1
    meta = (meta-center)/scale
    if not np.isfinite(meta).all():
        raise ValueError("Invalid training-only TCN scaling")
    target = np.asarray([np.asarray(r["current_target_s"])-median(r["current_prefix_s"]) for r in rows], dtype=np.float32)
    sx, mx, y = [torch.tensor(v, dtype=torch.float32) for v in (x[train], meta[train], target[train])]
    w = torch.tensor(weights/weights.sum(), dtype=torch.float32)
    model = PaceTCN(meta.shape[1])
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.001, weight_decay=0.0001)
    for _ in range(100):
        optimizer.zero_grad()
        loss = (((model(sx, mx)-y)**2).mean(axis=1)*w).sum()
        loss.backward()
        optimizer.step()
    model.eval()
    test_x, test_m = torch.tensor(x[test]), torch.tensor(meta[test], dtype=torch.float32)
    with torch.no_grad():
        values = model(test_x, test_m).numpy()
    path = folder/f"seed-{seed}.pt"
    torch.save({"state_dict": model.state_dict(), "center": torch.tensor(center), "scale": torch.tensor(scale)}, path)
    reloaded = PaceTCN(meta.shape[1])
    reloaded.load_state_dict(torch.load(path, weights_only=True)["state_dict"])
    reloaded.eval()
    with torch.no_grad():
        np.testing.assert_array_equal(values, reloaded(test_x, test_m).numpy())
    return values + np.asarray([median(rows[i]["current_prefix_s"]) for i in test])[:, None], file_sha256(path)


def checkpoint_tcn(rows, metadata, test, seed, folder):
    path = folder/f"seed-{seed}.pt"
    saved = torch.load(path, weights_only=True)
    model = PaceTCN(len(metadata[0]))
    model.load_state_dict(saved["state_dict"])
    model.eval()
    meta = (np.asarray(metadata, dtype=np.float32)-saved["center"].numpy())/saved["scale"].numpy()
    with torch.no_grad():
        values = model(torch.tensor(sequences(rows)[test]), torch.tensor(meta[test], dtype=torch.float32)).numpy()
    return values+np.asarray([median(rows[i]["current_prefix_s"]) for i in test])[:, None], file_sha256(path)


def run(histories, folder, arm, replay_checkpoints=False):
    data, baseline, metadata = load_sources()
    check_seal(histories)
    if histories["dataset_sha256"] != data["content_sha256"] or histories["sources"] != data["sources"]:
        raise ValueError("Alternative forecast cohort changed")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    rows = data["cases"]
    forecasts, models = {}, {}
    seeds = {str(s): {} for s in (41, 42, 43)}
    for event in sorted(data["sources"]):
        train = [i for i, row in enumerate(rows) if str(row["session"]) != event]
        test = [i for i, row in enumerate(rows) if str(row["session"]) == event]
        if not test:
            continue
        if arm == "tcn":
            output = folder/event
            output.mkdir(parents=True, exist_ok=True)
            draws, hashes = [], {}
            for seed in (41, 42, 43):
                if replay_checkpoints:
                    values, hashes[str(seed)] = checkpoint_tcn(rows, metadata, test, seed, output)
                else:
                    values, hashes[str(seed)] = train_tcn(rows, metadata, train, test, seed, output)
                draws.append(values)
                for i, pace in zip(test, values, strict=True):
                    seeds[str(seed)][i] = bounded(rows[i], pace)
            models[event] = {"training_events": sorted({str(rows[i]["session"]) for i in train}), "checkpoints": hashes}
            values = np.mean(draws, axis=0)
        else:
            unique = {}
            for i in train:
                r = rows[i]
                for stint, paces in ((r["stints"][0], [p["pace_s"] for p in r["reference_history"]]),
                                     (r["stints"][1], histories["histories"][i]["paces_s"])):
                    key = (str(r["session"]), r["driver"], stint, tuple(r["ages"]))
                    if key in unique and unique[key] != paces:
                        raise ValueError("Conflicting regime training block")
                    unique[key] = paces
            model = fit_regimes([np.diff(v) for v in unique.values()])
            models[event] = {**model, "training_events": sorted({key[0] for key in unique}), "training_blocks": len(unique)}
            values = [regime_forecast(rows[i]["current_prefix_s"], model)[0][-3:] for i in test]
        for i, pace in zip(test, values, strict=True):
            forecasts[i] = bounded(rows[i], pace)
        print(f"Scored {arm} on {event}", flush=True)
    result = score_forecasts(rows, data["sources"], forecasts)
    return seal({"schema": "compound-alternative-"+arm+"-v37", "dataset_sha256": data["content_sha256"],
                 "histories_sha256": histories["content_sha256"], "baseline_sha256": baseline["content_sha256"],
                 "source_sha256_lf": canonical_file_sha(Path(__file__)), "protocol_sha256_lf": canonical_file_sha(PROTOCOL),
                 "regime_implementation_sha256_lf": canonical_file_sha(BASE/"apex_engine/src/apexsim/research/pace_regimes.py"),
                 "result": result, "models": models, "audit": verified(result, data),
                 "seed_results": {s: score_forecasts(rows, data["sources"], f) for s, f in seeds.items()} if arm == "tcn" else {},
                 "persistent_failures_passing": sorted(set(EVENTS)-set(result["failed_events"])),
                 "development_qualified": result["qualified"], "new_holdout_acquisition_allowed": result["qualified"],
                 "candidate_accepted": False, "production_promotion": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--histories", type=Path, required=True)
    parser.add_argument("--checkpoints", type=Path, default=BASE/".cache/r041-v37-checkpoints")
    parser.add_argument("--arm", choices=("tcn", "regimes"), required=True)
    parser.add_argument("--replay-checkpoints", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, run(read_json(args.histories), args.checkpoints, args.arm, args.replay_checkpoints))
