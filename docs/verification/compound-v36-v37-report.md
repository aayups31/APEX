# R041 predictability and alternative forecasting investigation

The fresh TCN ensemble improves original-cutoff macro contrast MAE from
0.444004 to 0.418246 seconds and passes 10 of 24 races instead of nine.
It does not repair any of the seven persistent failures. Its average
improvement is not statistically decisive in this reused development
panel. R041 remains IN_PROGRESS and confirmation remains sealed.

[Matched-window protocol](../../research/protocols/COMPOUND_PREDICTABILITY_V36.md) ·
[Alternative-model protocol](../../research/protocols/COMPOUND_ALTERNATIVES_V37.md) ·
[Source review inventory](compound-v37-resource-review.json)

## Same targets, later observations

All 393 physical cases and target laps are identical at every cutoff.
The native rebuild verifies the original prefix clocks/paces and target
paces. All predictions retain the original bounds and are scored against
the original baselines and both labels. Later-cutoff results are diagnostics.

| Observed block laps | Target offsets after cutoff | Ridge MAE | Ridge races passing | Recent-persistence MAE | Persistence races passing |
|---|---|---:|---:|---:|---:|
| 1–3 | +7, +8, +9 | 0.444004 s | 9/24 | 0.585875 s | 5/24 |
| 1–5 | +5, +6, +7 | 0.411398 s | 12/24 | 0.469890 s | 6/24 |
| 1–7 | +3, +4, +5 | 0.396166 s | 13/24 | 0.412884 s | 15/24 |
| 1–9 | +1, +2, +3 | 0.337868 s | 17/24 | 0.306468 s | 18/24 |

The three-lap matched ridge reproduces the frozen baseline. At lap nine
only Qatar of the seven persistent failures passes the matched ridge's
full gate. Neither shortening the forecast nor this ridge family solves
every race. This establishes a dependence on later observations, not an
irreducible-error bound or proof that a hidden physical variable is the cause.
[Full forecasts and checkpoints](compound-v36-development.json) ·
[Verified native histories](compound-v36-histories.json)

Exploratory timing diagnostics compare the subject with matched peers
whose completed history is available at each diagnostic cutoff. At lap
nine, 322 cases have at least three peers remaining on their original
stints. On those cases, the baseline target residual correlates 0.510
with the subject's intervening pace change, 0.220 with median peer change,
and 0.419 with subject change minus peer change. These associations do
not separate tyre effects from traffic, driver behavior or energy use.
Recorded finish-line gaps are timing proxies and do not establish continuous
track proximity. No measured ERS state or driver-intention label was found.
[Intervening timing evidence](compound-v36-intervening.json)

## Fresh training on the original forecast task

Every training fit excludes its entire evaluation race. The TCN is an
APEX adaptation of causal dilated residual convolutions, trained from
scratch for the three long-horizon targets. It uses declared current and
completed-reference history plus original metadata. It uses no StratLab
weights, whole-race target normalization or post-cutoff current observations.
All three seeds use fixed training settings without held-out early stopping.

| Candidate | Macro contrast MAE | Races passing | Persistent failures repaired |
|---|---:|---:|---:|
| Frozen ridge | 0.444004 s | 9/24 | 0/7 |
| TCN seed 41 | 0.440463 s | 9/24 | — |
| TCN seed 42 | 0.430059 s | 10/24 | — |
| TCN seed 43 | 0.411129 s | 7/24 | — |
| Registered three-seed TCN ensemble | 0.418246 s | 10/24 | 0/7 |
| Three-state pace-increment HMM | 0.517192 s | 6/24 | 0/7 |
| Chronos-2, three aligned series | 0.567837 s | 4/24 | 0/7 |
| Chronos-2, completed-reference covariate | 0.627015 s | 2/24 | 0/7 |

The ensemble lowers MAE in 15 of 24 races. A posthoc race-resampled
95% interval for TCN minus ridge MAE is [-0.05499, +0.00037] seconds.
It includes zero. Seed variation and the reused development panel limit
the strength of the improvement claim. The model with the lowest seed
MAE also has the lowest seed race pass count. Point error alone cannot
substitute for the full compound-crossover contract.
[TCN forecasts](compound-v37-tcn.json) ·
[Regime forecasts and parameters](compound-v37-regimes.json)

Both Chronos arms were evaluated at the original cutoff on every case.
Neither improves the baseline. The 80% marginal lap intervals cover
86.01% and 84.48% respectively. These are separate per-lap intervals,
not joint crossover probabilities. The public 120M-parameter model was
loaded locally on CPU from revision
`29ec3766d36d6f73f0696f85560a422f50e8498c`, using
chronos-forecasting 2.2.2, float32, no remote code and no cross-learning
between evaluation cases. Its 477,930,472-byte safetensors file matched
the publisher SHA-256
`ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42`.
Pretraining exclusion is unverified, so these remain diagnostics even
apart from their poor gate results. Both recipes were declared before
the first Chronos prediction was inspected.
[Three-series forecasts](compound-v37-chronos-multivariate.json) ·
[Reference-covariate forecasts](compound-v37-chronos-reference.json) ·
[Reference-covariate addendum](../../research/protocols/COMPOUND_CHRONOS_REFERENCE_V37.md)

## Probabilities and gate assessment

A posthoc 1,024-path predictive simulation of each held-out HMM produces
crossover probabilities and 80% marginal lap intervals. It preserves
within-path dependence and uses no held-out labels in fitting. The Brier
score is 0.1422 versus 0.2328 for always predicting no crossover.
Race-excluded training prevalence gives 0.1805.
The nominal 80% intervals cover 91.35% of target laps, so the uncertainty
is not calibrated to its nominal level. Parameter uncertainty is omitted.
Calibration bins are uneven; useful probabilities are not yet proven.
[Uncertainty, race bootstrap and margin diagnostics](compound-v37-diagnostics.json)

Changing the diagnostic crossover margin changes the number of observed
events as well as the number of errors. It does not demonstrate repair of
the original 0.15-second task. All official results retain both labels,
each race's pace comparisons, at least half precision/recall where events
exist, and no alarms on negative controls.

The 24/24 conjunction is a demanding fixed-panel acceptance contract.
The illustrative independent calculation 0.95^24 = 0.292 is not an
estimate of APEX's pass probability: race outcomes and windows are
dependent, and neither equal nor 95% per-race pass probability has been
established. A separate operational probability contract should predefine
proper scores, calibration, decision costs and untouched confirmation.
It cannot retrospectively replace the current R041 gate.

## External resources and what transfers

The user's pasted analysis and all four illustrations were reviewed.
The private ChatGPT page could not be fetched. Public model cards,
papers, documentation and relevant implementation files were inspected.
Pinned repository revisions and local reviewed-file hashes are recorded
in the source inventory. These are bounded source reviews, not a claim
to have audited every line of every repository.

| Resource | Finding and action |
|---|---|
| [Chronos-2 repository](https://github.com/amazon-science/chronos-forecasting), [paper](https://arxiv.org/abs/2510.15821), [model](https://huggingface.co/amazon/chronos-2) | Supports multivariate and covariate forecasts. Pinned CPU benchmark uses safetensors and original clocks. Public pretraining descriptions do not certify exclusion of these specific F1 outcomes. |
| [StratLab weights](https://huggingface.co/VforVitorio/f1-strategy-models), [dataset](https://huggingface.co/datasets/VforVitorio/f1-strategy-dataset), [source](https://github.com/VforVitorio/F1-StratLab), [site](https://f1stratlab.com), [docs](https://docs.f1stratlab.com) | Source TCN predicts one-step fuel-adjusted degradation with a longer history. Its target, reported MAE and data split differ from R041. Overlapping pretrained weights were not used. The causal architecture was adapted and retrained. |
| [Pitwall](https://github.com/Hellblazer704/pitwall) | Hierarchical fuel/wear separation uses stint resets and pooling. Its design explicitly discusses fuel/track-evolution collinearity and prior-dependent separation. This is not an independent measured fuel channel. |
| [Kapoor tyre strategy](https://github.com/kylekapoor/f1-tyre-strategy) | The reviewed feature builder estimates race trend and reference pace from whole-race data. Applying that held-out race transformation at APEX's early cutoff would use future information. A causal refit would be a different experiment. |
| [Dynamax](https://github.com/probml/dynamax), [SSM](https://github.com/lindermanlab/ssm), [Pyro HMM tutorial](https://pyro.ai/examples/hmm.html) | Useful inference references, not supplied F1 intention models. A compact numerical Gaussian HMM was implemented and its inference checked against enumeration. Its states have no validated push/manage/defend interpretation. |
| [PyFy](https://pyfytelemetryf1.github.io/demo/sample-data/) and [releases](https://github.com/pyfytelemetryf1/pyfytelemetryf1-releases) | Provides game capture and example fuel/tyre/battery summaries. Existing samples are not controlled real-F1 interventions. A controlled game experiment needs collection of matched long stints with documented settings. |
| [BETTY project](https://pitt-mit-iac.github.io/betty-dataset/), [paper](https://arxiv.org/abs/2505.07266), [repository](https://github.com/PITT-MIT-IAC/betty-dataset) | Retains its external observability role. Previously acquired measurements do not establish the R041-length target experiment. See v34 qualification. |
| [Constructor reader](https://github.com/azimsh3r/BoxBoxAI/blob/main/brain/extract/mcap_reader.py), [messages](https://github.com/azimsh3r/BoxBoxAI/tree/main/driving-data/sd_msgs), [FSAE TTC](https://www.millikenresearch.com/fsaettc.html) | Prior schema/short-run review and access constraints remain recorded in v34. No missing long stints were fabricated. |
| [Spa dataset](https://huggingface.co/datasets/Nasim435/spa-francorchamps-lap-data), [F1 state-space paper code](https://github.com/colecappello12/F1_SSM_Paper) | The Spa page was unavailable through the current web reader. The state-space stint-reset idea was already adapted and tested in v26; its asymmetric model passed 5/24 races. Reusing it alone is not a new fix. |

[Earlier external thermal qualification](compound-v34-external-thermal-report.md) ·
[Earlier state-space results](compound-v26-report.md)

## Next work

Keep the TCN as a research candidate with a modest development improvement.
Before choosing another architecture, investigate where its residuals
persist under the original cutoff, using the new matched-cutoff evidence.
Any richer driving-regime model should add actually observed controls and
test their incremental value, rather than assign intention names to pace
clusters. Fuel/evolution estimation must use only pre-cutoff information
and preserve the official scoring labels. Measured-state or controlled-game
experiments should match the +7/+8/+9 horizon and remain separate from F1
qualification. Fresh confirmation opens only after full development success.

## Reproduce

```powershell
python research/scripts/compound_predictability.py --histories docs/verification/compound-v36-histories.json --output .cache/v36-replay.json
python research/scripts/compound_alternatives.py --histories docs/verification/compound-v36-histories.json --arm regimes --output .cache/v37-regimes-replay.json
python research/scripts/compound_alternatives.py --histories docs/verification/compound-v36-histories.json --arm tcn --output .cache/v37-tcn-retrain.json
python research/scripts/audit_compound_alternatives.py --tcn docs/verification/compound-v37-tcn.json --regimes docs/verification/compound-v37-regimes.json --output .cache/v37-diagnostics-replay.json
```
