# R041 matched-window predictability and alternative models

Register before scoring. Keep the v24 393 cases, original reference
histories, target laps, nomination/practice baseline, whole-race exclusion,
two-second bounds, both crossover definitions and all acceptance thresholds.
Confirmation stays sealed. Offsets +7/+8/+9 after the original cutoff
remain the only qualifying task.

Rebuild each current 12-lap block from the verified native clean-stint
inventory. Check the first three paces and clocks against current history,
and the last three paces against current targets. Preserve every case.
Save observed paces and clocks with source seals for offline replay.

At observed block lengths 3, 5, 7 and 9, keep targets 10–12 fixed. Compare
the frozen ridge, last-three-lap persistence and a matched ridge. The
matched ridge adds three inputs: the latest three observed lap paces
minus the original corresponding three prefix paces. At length 3 these
are identically zero, so require reproduction of the frozen ridge.
Later rows are diagnostic and cannot qualify the original forecast task.
All forecasts retain the original per-lap bounds and are scored against
the original labels/baselines, even for these later-cutoff diagnostics.

Report error, race passes, seven persistent failures, changed pace
between cutoffs, prediction error correlations with those changes, and
crossovers under both labels. Target values enter only training and
evaluation, never the input extractor. Enforce strict ordering and an
observation clock at each cutoff before the first target lap. Check
future perturbation invariance and source-binding failures.

Review Chronos-2, F1 StratLab's TCN, Pitwall, Kapoor's fuel model,
Dynamax, SSM, Pyro and PyFy from primary sources and pinned code where
available. Pretrained overlapping F1 weights cannot qualify this gate.
Any downloaded model must use safetensors, trust_remote_code=False,
and record an immutable revision. Contamination remains unproven unless
training provenance establishes exclusion of the evaluation outcomes.
Future race covariates cannot be supplied as known observations.

Alternative model evaluations must be declared before their results are
read. A compact probabilistic regime model may represent numerical pace
states, but cannot label them actual driver intentions without evidence.
Report probability calibration and margin sensitivity as diagnostics.
Neither a later cutoff, changed fuel labels, a relaxed gate nor synthetic
game results closes R041. An operational uncertainty contract may be
assessed separately while the original gate remains intact.
