# R041 full-stint residual dynamics and data foundation

The full-stint GRU residual experiment reduces original-cutoff macro pace
contrast MAE from 0.444004 to 0.425459 seconds and passes 10 of 24 races.
None of the seven persistent failures is repaired. The full-stint RSSM
residual passes 10 of 24 races with 0.440909 seconds MAE and also repairs
none of those seven failures. It does not improve on the GRU or earlier
TCN. R041 remains IN_PROGRESS and confirmation stays sealed.

## Frozen experiment and evidence

The [V38 model card](../models/pace-residual-v38.md) records the prediction
contract, checkpoint scope and limits on physical interpretation.

The [registered V38 recipe](../../research/protocols/COMPOUND_RESIDUAL_RSSM_V38.md)
observes three laps and imagines nine, scoring only offsets +7/+8/+9.
It trains dynamics on full clean stints, then fits a residual readout over
the frozen baseline. Whole evaluation races are excluded from dynamics
and readout training. Each training baseline prediction additionally
excludes its own race. Known future context is only age and compound.
No future controls or observed future pace enter imagination.

The [F1 lake receipt](motorsport-f1-lake.json) records 24,942 clean laps
from the 28 already opened events, with 11,092 consecutive twelve-lap
windows before outer-fold exclusions. These span 958 of 1,262 clean
stints and only 28 event/session pairs. Windows overlap and are not
independent observations. The training loss weights races equally and
stints equally within race. All permanent benchmark weekends remain
excluded. No new race outcomes were acquired for this comparison.

| Original-cutoff forecast | Races passing | Macro contrast MAE | Persistent failures repaired |
|---|---:|---:|---:|
| Frozen nomination/practice ridge | 9/24 | 0.444004 s | 0/7 |
| V37 three-seed TCN ensemble | 10/24 | 0.418246 s | 0/7 |
| V38 full-stint GRU residual | 10/24 | 0.425459 s | 0/7 |
| V38 full-stint RSSM residual | 10/24 | 0.440909 s | 0/7 |

[GRU forecasts, fold identities and readouts](compound-v38-gru.json) ·
[GRU checkpoint replay and diagnostics](compound-v38-gru-audit.json)

[RSSM forecasts, fold identities and readouts](compound-v38-rssm.json) ·
[RSSM checkpoint replay and diagnostics](compound-v38-rssm-audit.json)

The replay reloads all 24 GRU checkpoints, checks the Parquet seals and
whole-race exclusion identities, reproduces all 393 forecasts and the
stored trajectory diagnostics, and independently checks the original
48 race/label gates. Thirteen races have lower average error than the
baseline; the race-resampled 95% interval for the mean error difference
is [-0.048762, +0.008447] seconds. This reused development panel does
not establish a reliable generalization gain.

The GRU has one deterministic path: its sampled interval width and
coverage are zero. Its binary crossover Brier score is 0.202290, compared
with 0.180477 for race-excluded prevalence and 0.232824 for always predicting
no crossover. It is not a probabilistically calibrated forecast.

The RSSM replay also reloads all 24 checkpoints and reproduces every
forecast, sampled diagnostic and original gate. Its race-resampled 95%
error-difference interval is [-0.025684, +0.018197] seconds, with lower
average error in 11 races. Its crossover probabilities improve Brier
score to 0.162621 against 0.180477 for race-excluded prevalence. However,
its nominal 80% marginal pace intervals cover only 50.21% of target laps,
despite a mean interval width of 0.829138 seconds. High-probability calls
are overconfident: the 85 calls averaging 95.48% probability have an
observed crossover frequency of 65.88%. Prior-latent sampling omits
parameter uncertainty and a separately calibrated observation-error model.
These probabilities and intervals are diagnostic, not accepted decision
confidence or a replacement for the original gate.

The remaining persistent failures are concrete:

| Race | RSSM result under the original two labels |
|---|---|
| Qatar 2025 | No crossover alarms; pace errors 0.456/0.504 s still exceed required comparisons |
| Mexico 2025 | Matches 0 of 7 and 2 of 10 observed crossovers; recall remains too low |
| Italy 2025 | Removes the GRU's two false alarms per label, but pace still fails |
| Hungary 2025 | Matches only 2 of 14 and 2 of 13 observed crossovers |
| China 2025 | Matches neither of two observed crossovers per label, with pace failures |
| Singapore 2023 | Two/one false alarms on the two negative-control labels |
| Monza 2024 | Misses the one observed crossover and fails pace comparisons |

This is an empirical failure of the registered small recipe. It neither
identifies the missing physical cause for each race nor establishes that
the complete proposed world-model architecture will solve them.

## Delivered acquisition infrastructure

- Immutable, hash-bound Parquet lap and sensor partitions; canonical
  official-timing lineage, cross-provider deduplication, domain separation,
  native clocks, unit checks, missingness and source-rights records.
- A [local DuckDB catalogue](motorsport-catalog.json) with 24,942 F1 laps
  and [630,384 road sensor rows](motorsport-road-sensor-acquisition.json)
  from 210,128 native packets in 1,755 recordings. The road source measures
  internal gas temperature, gauge pressure and speed; unknown provider
  interpolation and unavailable arrival clocks prevent causal pace-training
  claims. Road and F1 records remain in separate domains.
- [F1AUDIO inspection](motorsport-f1audio-inspection.json): access is open
  under CC BY-NC-ND 4.0. A bounded existing-Monza inspection reads one
  90,507-row driver manifest. Audio embeddings are not acquired or used
  for training. Absolute clock alignment and permitted training reuse
  remain unresolved.
- [KIT force inspection](motorsport-kit-force-inspection.json): verified
  all four BagIt payload checksums and parsed 60 TYDEX coordinate exports
  containing 1,858 exported curve rows. These represent 32 measurement
  lineages, including 28 paired H/W views and four W-only exports. Native
  scales and coordinate frames are preserved. Simulated slalom files are
  identified separately. This is road-tyre bench evidence under NC-SA
  terms, with no fitted calibration or demonstrated F1 forecasting value.
  Dataset attribution: Philipp Bühler, with Meng Zhang and Martin Gießler,
  Karlsruhe Institute of Technology, [original dataset](https://doi.org/10.35097/p0rr2jc5wmf0drf8).
  The inspection provides checksums, counts and scaled ranges; attribution
  and [CC BY-NC-SA 4.0 terms](https://creativecommons.org/licenses/by-nc-sa/4.0/)
  remain attached to these derived summaries.
- [F1 25 capture](../research/F125_CAPTURE.md): lossless datagrams,
  arrival timestamps, versioned player-car decoding, flashback segmentation,
  file integrity checks and replay. Protocol fixtures are explicitly labelled;
  there are no actual game recordings or qualified twelve-lap game windows.
- [44-endpoint source inventory](motorsport-source-inventory.json) and
  [acquisition disposition](../research/MOTORSPORT_DATA_ACQUISITION.md),
  including unavailable raw sources, dataset restrictions and duplicate
  official timing lineages. Toyota's hackathon rules do not authorize
  arbitrary reuse; OpenWEC lap/stint acquisition still needs an API key.

Raw archives, Parquet, the SQL database, audio metadata payloads and model
checkpoints stay in ignored local cache paths. Git contains code, schemas,
tests, hashes, rights records and aggregate scientific evidence.

## Implementation verification

The [verification receipt](compound-v38-verification.json) binds the two
model results, checkpoint audits, data-source receipts and package builds.
[CI for final source commit b46ad20](https://github.com/aayups31/APEX/actions/runs/46215162765)
passes 974 tests on each of Python 3.11 and 3.12, plus all existing workflow
replay, benchmark-reservation, physics, strategy and policy verification
steps. Local wheel and source-distribution builds succeed; the wheel's
three new runtime modules match current source after newline normalization.
The KIT attribution change is included in that complete CI run and also
passes both focused force-source tests locally. The earlier implementation
CI run also passes 974 tests per Python version. All runtime and test lint
checks pass.

The capture CLI also passes an actual loopback UDP smoke test with six
explicitly fixture-origin datagrams, including three deliberately invalid
packets. All six survive raw replay. This is no claim of a real game session.
Implementation checks pass while R041's forecasting acceptance remains unmet.

## Remaining decisions

The compact RSSM learns lap-pace dynamics from three observed paces, tyre
age and compound. The frozen baseline supplies additional existing features
to its residual readout. The experiment does not yet implement the proposed
joint physical/behavioural state encoder, coupled field dynamics or
multi-domain pretraining. Latent dimensions have no identified tyre, fuel,
ERS or driver-intention meaning. This is a small adaptation of APEX's
existing GRU/Gaussian RSSM, with a fixed single seed and training recipe;
the evidence is limited to that recipe and this reused development panel.

Next, freeze an expanded 2022–2025 training/session plan against every
development and confirmation exclusion, reuse archives before downloading,
and measure additional independent session coverage. Build a causal context
join for car-specific measured observations and field conditions, with
channel masks and arrival clocks, before the next registered dynamics
ablation. Do not equate the
proposed 150–180-race acquisition target with an acquired corpus. Qualify
new car-specific inputs at the actual cutoff and demonstrate incremental
predictive value before integration. Full development success followed by
a separately frozen fresh confirmation is still required to close R041.
