# R041 full-stint residual dynamics and data foundation

The full-stint GRU residual experiment reduces original-cutoff macro pace
contrast MAE from 0.444004 to 0.425459 seconds and passes 10 of 24 races.
None of the seven persistent failures is repaired. The RSSM experiment is
still running at this checkpoint; this document will be updated with its
complete result. R041 remains IN_PROGRESS and confirmation stays sealed.

## Frozen experiment and evidence

The [registered V38 recipe](../../research/protocols/COMPOUND_RESIDUAL_RSSM_V38.md)
observes three laps and imagines nine, scoring only offsets +7/+8/+9.
It trains dynamics on full clean stints, then fits a residual readout over
the frozen baseline. Whole evaluation races are excluded from dynamics
and readout training. Each training baseline prediction additionally
excludes its own race. Known future context is only age and compound.
No future controls or observed future pace enter imagination.

The [F1 lake receipt](motorsport-f1-lake.json) records 24,942 clean laps
from the 28 already opened events, with 11,092 consecutive twelve-lap
windows before outer-fold exclusions. Windows overlap and are not
independent observations. The training loss weights races equally and
stints equally within race. All permanent benchmark weekends remain
excluded. No new race outcomes were acquired for this comparison.

| Original-cutoff forecast | Races passing | Macro contrast MAE | Persistent failures repaired |
|---|---:|---:|---:|
| Frozen nomination/practice ridge | 9/24 | 0.444004 s | 0/7 |
| V37 three-seed TCN ensemble | 10/24 | 0.418246 s | 0/7 |
| V38 full-stint GRU residual | 10/24 | 0.425459 s | 0/7 |
| V38 full-stint RSSM residual | Pending | Pending | Pending |

[GRU forecasts, fold identities and readouts](compound-v38-gru.json) ·
[GRU checkpoint replay and diagnostics](compound-v38-gru-audit.json)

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

## Remaining decisions

Complete and replay the RSSM result before choosing the next model study.
This compact latent model is not a full Dreamer implementation and its
latent dimensions do not establish identified tyre, fuel, ERS or driver
intention states. Any stochastic intervals must be checked empirically;
sampling alone does not imply calibration.

Next, freeze an expanded 2022–2025 training/session plan against every
development and confirmation exclusion, reuse archives before downloading,
and measure additional independent session coverage. Do not equate the
proposed 150–180-race acquisition target with an acquired corpus. Qualify
new car-specific inputs at the actual cutoff and demonstrate incremental
predictive value before integration. Full development success followed by
a separately frozen fresh confirmation is still required to close R041.
