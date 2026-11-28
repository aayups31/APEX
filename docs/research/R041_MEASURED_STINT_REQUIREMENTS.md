# Measured telemetry needed for the next R041 proof

R041 predicts three lap times at offsets 7, 8 and 9 after the forecast
cutoff. A short segment that reconstructs temperature over seconds does
not validate that task. The current full F1 gate uses paired different-
compound stints with matched tyre ages, 12 consecutive eligible laps,
known reference history and the first three current laps at the cutoff.

Request or acquire a small sensor-only subset with the following fields.
Camera and LiDAR streams are unnecessary for this experiment.

| Required information | Purpose |
|---|---|
| Recording, session, vehicle and tyre-set identity | Prevent joins across cars, restarts or sets |
| Continuous monotone timestamps and lap boundary timestamps | Establish the forecast cutoff and 7–9-lap target offsets |
| Long continuous stints, at least 12 timed laps per eligible window | Match the registered F1 horizon |
| Separate collection sessions for training and evaluation | Prevent adjacent-sample leakage and test transfer |
| Per-wheel surface temperature and the precise sensor location | Supervise and evaluate the thermal observer |
| TPMS temperature and absolute pressure, if recorded | Distinguish internal state from surface observations |
| Speed, throttle, brake, position and their actual sample timestamps | Construct the masked inputs available in public F1 telemetry |
| Warm-up history, pit transitions, compound and tyre age | Establish initialization and stint boundaries |
| Ambient/track temperature and fuel or fuel-use measurements, if recorded | Separate thermal boundaries and fuel-related pace changes |
| Units, sensor calibration, missing-value flags and clock synchronization | Avoid treating placeholders or resampling as measurements |
| Explicit terms permitting research use and publication of aggregates | Keep acquisition and evidence publication reproducible |

Data without compound transitions can support a narrower external
thermal-state-to-pace test, but cannot reproduce the complete compound
crossover task. A single session can qualify channel availability but
cannot establish independent session transfer. Short runs may still
identify parts of the thermal response but cannot establish long-horizon
pace benefit.

Freeze the evaluation protocol before inspecting outcome performance.
The first comparison gives only the privileged model measured tyre state
at the cutoff. Its matched control uses public-compatible history.
Neither model sees future measured state or future controls. Training
and model selection exclude the entire evaluation session. Both predict
the same pace targets and are scored against the same persistence and
history baselines. If measured state adds no reproducible value at the
required horizon, stop treating hidden-temperature reconstruction as a
demonstrated route to R041 closure.

If privileged state helps, test the masked estimator on the same external
forecast task. Preserve a new independent confirmation set. Transfer to
F1 requires a separate validation of the actual pre-cutoff inputs and the
unchanged 393-case development gate, followed by fresh confirmation.
Neither external temperature accuracy nor an externally trained physical
model substitutes for those F1 results.
