# R041 thermal-memory pace test

R041 remains **IN_PROGRESS**. The new causal thermal-memory candidate
passes 9 of 24 supported development races, the same count as the frozen
nomination/practice baseline, with slightly higher contrast error. It
repairs none of the seven persistent race failures. The registered
continuation condition fails. Fresh confirmation stays unopened.

[Protocol](../../research/protocols/COMPOUND_THERMAL_MEMORY_V35.md) ·
[Derived inputs](compound-v35-thermal-features.json) ·
[Model checkpoints and results](compound-v35-development.json) ·
[Independent gate and fuel audit](compound-v35-failure-audit.json)

## What was tested

The observer uses verified native F1 speed histories at the original
forecast cutoff. A causal longitudinal heating proxy drives APEX's
two-node heat balance. Unsupported telemetry resets the observer.
Each tyre/history group starts separately. The model retains explicit
coverage and initialization sensitivity. The temperature responses are
features of a declared physical prior, not measured F1 temperatures.

The candidate adds the thermal response and its recent change to an
exposure control with identical history support. Both use the existing
race-excluded three-output ridge, with all 393 comparisons, the original
lap bounds and both crossover definitions. Four additional races with
no eligible cases remain in the source inventory.

| Forecast | Races passing | Macro contrast MAE |
|---|---:|---:|
| Frozen nomination/practice baseline | 9 / 24 | 0.444004 s |
| Aggregate heating exposure and support | 8 / 24 | 0.444966 s |
| Exposure plus thermal memory | 9 / 24 | 0.446043 s |

Current-history support exists in 357 of 393 cases, with all three groups
supported in 267. Among the seven persistent failures it exists in
116 of 131 cases, with all groups supported in 85. Unsupported cases are
retained. The candidate gains two races and loses two relative to the
frozen baseline. The independent replay checks all 48 race-label gates.

| Persistent race | Main remaining failures |
|---|---|
| Qatar 2025 | Pace worse than persistence |
| Mexico City 2025 | Only 1 of 7 and 1 of 10 crossovers recovered |
| Italy 2025 | False crossover in a negative-control race; pace error |
| Hungary 2025 | Only 3 of 14 and 3 of 13 crossovers recovered |
| China 2025 | Neither of 2 crossovers recovered under either definition; pace error |
| Singapore 2023 | 2 and 1 false crossovers under the two definitions |
| Monza 2024 | Missed the sole crossover under one definition, false alarms and pace error |

Fuel uncertainty does not explain all remaining failures. The candidate
makes 85 errors on the 492 decisions stable over the registered fuel
range, compared with 81 for the baseline. Among the persistent races it
makes 28 errors on 180 stable decisions, compared with 29 for the baseline.
No label or acceptance threshold was changed.

## Forecast horizon and initialization

The exact target is the final three laps of each 12-lap block, after
observing its first three laps. Every case therefore forecasts offsets
**7, 8 and 9 laps after the cutoff**. Earlier conversational shorthand
calling this the next three laps was inaccurate. The audit now records
and checks these offsets explicitly.

For the fixed thermal prior, a +/-20 K starting-state perturbation leaves
median half-widths of 8.02 K in tread and 10.25 K in carcass response at
the end of supported input groups. These are declared-model sensitivity
values, not measured error bars. Known speed inputs alone do not resolve
the unknown starting temperature. The fixed parameters and forcing proxy
are also not calibrated F1 tyre properties.

The [v34 measured-data pilot](compound-v34-external-thermal-report.md)
showed that a measured initial temperature can help track temperature
changes on short external runs. Neither that result nor the v35 F1
screen establishes that an observable tyre state improves pace at
R041's 7–9-lap target horizon.

## Verification and next decision

Final implementation verification completed at commit
`0f3ac82ea82bf49c0816b111e4282c5790ea3936`. All **950 tests passed**
locally from the engine directory, and all 950 passed on each of Python
3.11 and 3.12. Both CI jobs completed successfully, including package
builds, scientific replays and the remaining smoke workflows.
[Successful CI run](https://github.com/aayups31/APEX/actions/runs/46180820429) ·
[Verification receipt](compound-v35-verification.json)
The local wheel and source distribution also built successfully and each
contained the exact tested thermal observer source. This verifies the
software and evidence pipeline. The development prediction result above
still fails R041's acceptance gate.

Two native extractions produced identical feature values, forecasts and
decisions. After binding the thermal parameters in the receipt, the
offline model replay reproduced the final result bytes. Tests check
agreement with an independent ODE integration, initial-state sensitivity,
future-input perturbation, telemetry-gap resets, provenance/cutoff
rejection and refitting every race with independent gate replay.

Three existing Python 3.11 CI replay failures were also traced to tiny
floating-point aggregation differences. Replay tests now check artifact
seals, metadata, counts and decisions exactly, with 1e-12 absolute and
relative tolerances for regenerated floating-point metrics. Dedicated
checks ensure that changed decisions, counts, sources and tampered seals
still fail. This does not change any R041 qualification criterion.
[Python's summation change](https://docs.python.org/3/whatsnew/3.12.html#other-language-changes)

The next useful thermal experiment needs synchronized measured tyre state
and continuous timed stints long enough for the actual target horizon,
with separate training and evaluation sessions. First compare a predictor
given measured state at the cutoff with a matched masked-input control.
Use the same future target for both, and withhold all future sensors from
both. A measurable gain would justify developing the masked state observer.
Then test its incremental value on the original F1 gate and, only after a
complete development pass, fresh confirmation. External-car success
alone cannot close R041.

The BETTY data link still led to a coming-soon page when checked on
2026-11-28. The already acquired BETTY plot, short Constructor export
and Stanford logs do not provide a verified R041-length paired-stint
evaluation. [BETTY download status](https://pitt-mit-iac.github.io/betty-dataset/coming_soon.html)
The [required data contract](../research/R041_MEASURED_STINT_REQUIREMENTS.md)
specifies the next acquisition without assuming that more data guarantees
success. No external messages were sent and no new holdout was opened.

## Reproduce

```powershell
python research/scripts/compound_thermal_memory.py --prepare --features .cache/r041-v35-features.json --output .cache/r041-v35-development.json
python research/scripts/compound_thermal_memory.py --features docs/verification/compound-v35-thermal-features.json --output .cache/r041-v35-replay.json
python research/scripts/audit_compound_thermal_memory.py --output .cache/r041-v35-audit.json
python -m pytest -q apex_engine/tests/test_thermal_memory.py
```
