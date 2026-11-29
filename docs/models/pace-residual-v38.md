# Full-stint pace residual models, V38

**Status:** rejected for full R041 acceptance; research only. Production
promotion is disabled. The models do not establish R2 public-data calibration.

## Prediction contract

Observe three consecutive clean laps and imagine the next nine. Score only
future offsets +7, +8 and +9. Inputs to the dynamics model are prefix pace,
tyre age and compound. Pace is the existing fuel-corrected proxy, centered
on the observed three-lap median. Future age and the continuing compound
are declared context; future observed pace and unknown controls are masked.

The GRU has hidden width 32. The Gaussian RSSM has deterministic width 32
and stochastic width eight. Both adapt existing APEX model implementations.
A three-output ridge readout, alpha 10, combines imagined pace offsets with
the existing frozen baseline offsets to predict its missing residual.
Final lap forecasts retain the original per-lap +/-2-second bounds.
Both crossover definitions are derived from the same three forecast laps.

## Training and artifact scope

The source-bound lake contains 24,942 clean laps from 28 opened race
sessions, with 11,092 overlapping twelve-lap windows across 958 supported
stints. These are not 11,092 independent experiments. Race and stint
weights limit duplication in the training loss. Each outer evaluation race
is entirely excluded. Nested training baseline fits exclude both the
outer race and the training case's own race. Normalization uses training
data. The fixed recipe uses 100 epochs, AdamW and one seed.

There are 24 evaluation-fold checkpoints per family, stored locally under
ignored cache paths. These are evaluation artifacts, not a single accepted
all-data deployment checkpoint. Source/protocol hashes, fold identities,
checkpoint hashes, readouts and all original-gate forecasts are committed.
Every checkpoint has been reloaded and its predictions reproduced.

## Results and limitations

Both families pass 10/24 races; frozen ridge passes 9/24. GRU macro contrast
MAE is 0.425459 s; RSSM is 0.440909 s; ridge is 0.444004 s. The earlier TCN
ensemble is better on average at 0.418246 s. Neither V38 family repairs any
of the seven persistent failures. Race-resampled improvement intervals
include zero. Confirmation remains sealed.

RSSM prior-latent trajectories improve crossover Brier score to 0.162621
against race-excluded prevalence at 0.180477, but nominal 80% pace intervals
cover only 50.21%. Parameter uncertainty and a separately calibrated
observation-error model are absent. High-probability calls are overconfident.
The GRU is deterministic and supplies no meaningful uncertainty interval.

Latent dimensions are not identified tyre temperature, wear, fuel, ERS or
driver intentions. No external physical/simulation pretraining, coupled
field model or complete physics-informed state encoder was fitted in V38.
Source rights, sensor clocks and incremental F1 predictive value must be
qualified before any new domain enters training. The repeatedly reused
development panel cannot provide independent confirmation.

[Registered recipe](../../research/protocols/COMPOUND_RESIDUAL_RSSM_V38.md) ·
[Results and failure table](../verification/compound-v38-report.md) ·
[Verification receipt](../verification/compound-v38-verification.json) ·
[Acquisition catalogue](../research/MOTORSPORT_DATA_ACQUISITION.md)
