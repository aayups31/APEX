# R041 alternative forecasting screen

Freeze before viewing model results. Use the sealed v24 cohort and baseline,
v36 verified native histories, 393 cases, original cutoff and original
targets +7/+8/+9. Preserve race exclusion, scoring labels and +/-2 s per-lap
bounds. Never select a recipe against held-out race results. All models
are research candidates and need the full development and fresh confirmation
gate before acceptance. No pretrained F1 StratLab weights are used.

## Temporal convolutional adaptation

Adapt the causal left-padding, residual dilated convolution structure
reviewed in F1 StratLab, reimplementing in APEX. This is not reproduction
of its one-step degradation target or its reported metrics. Inputs are
three aligned observed current laps, the corresponding first three and
last three completed reference laps, and tyre ages divided by 40. Center
all pace channels by the original current prefix median. The full frozen
nomination/practice vector is a separate metadata input standardized on
the training races only. Forecast three target offsets directly.

Use width 32, two residual blocks with two kernel-3 convolutions each,
dilations 1 and 2, per-timestep layer normalization, GELU and dropout 0.1.
Concatenate the final step with metadata, then a linear three-output head.
Train with equal-race/deduplicated-target weights from the existing ridge,
AdamW learning rate 0.001, weight decay 0.0001, 100 full-batch epochs,
seeds 41, 42 and 43. No early stopping or tuning against test outcomes.
The mean of the three deterministic predictions is the sole TCN candidate.
Report all seed results. Save checkpoints locally and verify reloads.

## Numerical pace-regime adaptation

Fit a three-state Gaussian hidden Markov model to lap-to-lap pace
increments on training races only. Deduplicate reference and current
12-lap blocks by event, driver, stint and ages. Initialize means to
the 20th/50th/80th increment percentiles, common standard deviation
at least 0.1 s, uniform initial probabilities and 0.8 diagonal
transition probabilities. Run 30 EM steps with a variance floor 0.01 s^2
and unit pseudocounts for initial/transition probabilities. Fit all
compounds jointly for this first screen. Infer current regime from the
two observed current-prefix increments. Propagate mean increments for
nine steps and score steps 7–9 anchored to the last observed pace.
States are numerical latent regimes, not validated driver intentions.
Save all training event identities and learned parameters. Independently
check the forward likelihood and mean propagation on a tiny enumerated
model. Fit no state on the evaluation race.

## Chronos-2 zero-shot adaptation

Pin amazon/chronos-2 model revision and chronos-forecasting 2.2.2. CPU
float32, evaluation mode. Build a multivariate input with three series
aligned by tyre-age offset: current observed prefix and first/last three
completed reference paces. Center by current-prefix median. Future values
of all three series remain unknown to the model. Predict nine steps and
score the current series at steps 7–9. No peer data aligned by wall clock
is silently treated as synchronous lap-age data. Quantile median is the
point candidate. Record quantile intervals separately; marginal quantiles
do not specify a joint crossover probability. Its training source lists
do not certify F1-outcome exclusion, so treat this as a contamination-
unverified diagnostic even if the scoring gate passes.

Before the first Chronos model result is observed, add a second fixed
arm: current prefix as the target, completed reference prefix as a past
covariate, and the completed reference block's remaining nine laps as
a known future covariate indexed by tyre age. Every reference timestamp
must precede the original current cutoff. These are historical reference
measurements, never current-stint future observations. Keep both arms
separate and report both without selecting against evaluation results.

## Common report

For every point candidate reconstruct both crossover decisions from one
three-lap forecast and independently replay every original race gate.
Report per-race and aggregate error, persistent failures and original
qualification. Report point-decision sensitivity at crossover margins
0.05, 0.15 and 0.30 s as supplemental diagnostics; official labels stay
at 0.15 s. Probability/interval calibration must be scored on held-out
races when supplied. Do not infer irreducibility from one model family
or turn all-race gate strictness into permission to relax it.
