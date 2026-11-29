# R041 full-sequence residual dynamics and research lake

Register before results. Retain the original R041 v24 cohort, all gates,
confirmation reservations and whole-race training exclusions. Keep the
v37 TCN, HMM and Chronos results as separately reported experiments.

## Corpus and domain rules

Inventory local verified archives before downloads. Start with complete
clean stint sequences from the 28 already opened v24 events. Reuse their
existing masks, corrected native age clocks and declared fuel prior.
Register the full available laps, not just 393 compound comparisons.
Canonical raw timing lineage is shared between mirrors, so copies are
not independent training observations. Keep physical non-F1 vehicles,
endurance timing, games and F1 in different domains. Preserve missing
channels and their units. No latent dimension is named a measured fuel,
ERS, tyre or intention state without independent supervision.

Use immutable Parquet partitions, source receipts, schema hashes and
measurement lineage. Check the permanent benchmark guard before native
payload reads. Do not acquire whole-season payloads that include sealed
events. Unknown/restricted reuse rights block acquisition/training of a
new source until resolved. Public metadata inspection is separate from
raw data acquisition. Do not send access requests without explicit
authorization to send messages.

## Compact model experiment

Use every 12-consecutive-age window from the clean full-stint corpus.
Deduplicate by event/driver/stint/ages and exclude the entire test race
from every dynamics and residual fit. Training windows may overlap;
weight each race equally and stints equally within race. Observe three
laps and imagine nine. Center each window's pace by its first-three-lap
median. Known context is tyre age/40 and one-hot compound. Future controls,
measured targets and unknown physical states cannot enter imagination.

Compare a deterministic GRU with a compact Gaussian RSSM adapted from
APEX's existing implementation. Hidden width 32, RSSM latent width 8.
Use AdamW lr .001, weight decay .0001, 100 full-batch epochs, seed 38041.
GRU minimizes nine-step prior-only MSE. RSSM minimizes posterior
reconstruction MSE + .01 KL + .1 prior-imagination MSE. No held-out
early stopping or hyperparameter selection. This is a small research
adaptation, not a full Dreamer reproduction or validated physical world model.

After dynamics fitting, freeze it. Train a three-output ridge residual
readout (alpha 10, train-only scaling and original case weights) from
the model's imagined offsets at +7/+8/+9 and the original baseline
offsets to the three pace residuals missing from the baseline. Construct
training baseline predictions with nested whole-race exclusion, excluding
both the outer evaluation race and each training case's own race.
Use the frozen original baseline for the outer evaluation race.

The RSSM readout uses the mean of 128 seeded prior trajectories as its
input. Its final forecast is baseline plus predicted residual, bounded
per lap by the original +/-2 seconds. The GRU has the same residual
readout. Store all fold training identities, source seals and checkpoints.
Compare frozen ridge, GRU residual and RSSM residual on every original
gate. Verify current-target perturbation invariance at inference,
reserved-event rejection, full-race training exclusion, checkpoint reload
and sequence gap handling. Only full development success permits fresh
confirmation. Sampling alone does not establish calibrated uncertainty.
