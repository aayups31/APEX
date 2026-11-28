# R041 causal thermal-memory pace screen

The v34 external experiment found a benefit from measured starting
temperature but did not qualify a masked temperature estimator. Its
recordings do not establish a continuous three-lap pace forecast. This
screen asks a narrower, directly testable question on the existing F1
cohort: does the time ordering of an observed heating proxy improve pace
forecasts beyond aggregate exposure and history support?

Freeze this protocol before fitting. Retain all 393 v24 cases, 28 source
events (24 supported), whole-race exclusion, nomination/practice features,
ridge penalty, training-only standardization, two-second lap bounds and
both original crossover/error gates. No new race outcomes are acquired.

## Inputs and state

Reload only the hash-verified native speed streams and lap clocks from
the v24 inventory. Use the same three groups of three completed laps:
current prefix, reference prefix and reference target. A reference target
is historical and must be complete before the current forecast cutoff.
Each group starts a separate observer. Do not bridge the unobserved
interval between the reference groups or reuse a state across tyre sets.

Resample speed causally at 2 Hz using the latest sample at or before
each grid point, no older than one second. Accept finite speeds in
[0, 120] m/s. Reject unordered clocks. Missing support resets the observer.
The final contiguous segment must span at least 60 seconds and at least
90% of the group's grid must be supported. Unsupported groups retain
explicit masks, elapsed time and coverage with zero power and heat-response
features; they never remove an evaluation case.

Use the backward speed derivative, bounded to +/-30 m/s^2, and the
declared longitudinal heating proxy `30 * speed * abs(acceleration)` W.
Integrate the previous frame's forcing with APEX's existing two-node
thermal parameters and 298.15 K fixed road/air boundaries. Start both
nodes at that boundary. These are driven heat-response features, not
estimates of measured F1 temperature. No tyre-sensor channels, future
controls, future lap times, inferred lateral force, pressure or wear
enter the observer.

Record the final tread/carcass responses and their changes over the last
30 seconds. Propagate a separate homogeneous two-node sensitivity to an
unknown initial temperature. Report the remaining tread/carcass spread
from a +/-20 K perturbation of both initial nodes. This is sensitivity,
not an empirically calibrated confidence interval. No tuning of thermal
parameters or initial temperature against this development cohort.

## Matched comparison

For each group the exposure control adds mean proxy power, mean proxy
power in the last 30 seconds, final contiguous elapsed time, coverage,
and the support flag to the frozen baseline. The sole candidate adds
the four heat-response features and the two initial-state sensitivities
per group to exactly that control. Scale powers by 1000 W, times by
300 s, and temperatures by 10 K before training-only standardization.
Use the existing three-output bounded ridge and independently replay
its saved checkpoints and all race-label decisions.

Report coverage, per-race pass counts and macro contrast MAE for the
frozen baseline, exposure control and candidate. Report the seven
persistent failures explicitly. Continue this proxy direction only if
it improves race pass count over both controls, recovers at least one
persistent failure and lowers MAE relative to both controls. Full
development qualification remains required before fresh confirmation.
Passing this screen alone never closes R041 or promotes production.

Verify causal truncation and immunity to post-cutoff perturbations,
reset behavior, independent ODE agreement and initial-state sensitivity.
Archive derived feature receipts and source hashes for offline model
replays without redistributing raw telemetry.
