# APEX motorsport research data catalogue

The catalogue distinguishes acquisition, source rights, independent
measurements, training eligibility and forecasting evidence. Dataset size
alone does not qualify a source for R041. All permanent benchmark weekends
and each model's entire evaluation race remain excluded from training.

## Implemented foundation

- Immutable, source-bound Parquet lap partitions with canonical event IDs,
  domains, native clocks, original archive hashes and pace truth labels.
- Common sensor registry distinguishing surface/internal temperature and
  gauge/absolute pressure, with native sensor identity, arrival-time
  missingness, provider interpolation uncertainty and original row labels.
- A local DuckDB catalogue containing 24,942 existing clean F1 laps and
  630,384 separate road-vehicle sensor rows. The F1 corpus has 11,092
  continuous 12-lap windows from 28 already opened events. The physical
  sensor corpus has 210,128 original packets from 1,755 recordings.
- Mirror deduplication by measurement lineage, not provider branding.
  Conflicting copies fail validation. Explicit whole-event exclusions
  happen before the held-out Parquet payload is read.
- A bounded public-metadata survey of all 44 supplied source/method
  endpoints, including TracingInsights season repositories 2018–2026.
  An HTTP success status never grants acquisition or training permission.

Raw archives, Parquet files, the SQL database and trained checkpoints stay
under ignored `.cache/` paths. Git contains importers, schemas, hashes,
source/rights records, tests and aggregate evidence. An available channel
is not automatically a measured, synchronized or causal channel.

## Sources and current disposition

| Source | Verified status | Use in this pass |
|---|---|---|
| Existing FastF1/OpenF1 archives | Already verified development evidence; 28 events, canonical official-timing lineage | Full clean stints imported; research use retains existing source terms and unresolved commercial reuse |
| TracingInsights 2018–2026, F1Archive, StratLab dataset, curated Zenodo 2024 | Primarily overlapping official timing observations | Metadata inventory; no blanket season archive is ingested across sealed weekends |
| [F1AUDIO](https://zenodo.org/records/21186137) | Zenodo currently marks access **open**, with **CC BY-NC-ND 4.0**; this corrects the earlier restricted-access assumption | Bounded Monza ZIP directory inspection and one 90,507-row driver manifest. Audio embeddings are not yet acquired or trained on; training reuse review and absolute clock alignment remain unresolved |
| [Toyota GR Cup](https://hackthetrack.devpost.com/rules) | Supplied portal returns 404. Official competition rules limit dataset use to that hackathon and prohibit other use/sharing without permission | Record source and schema references; no raw telemetry acquired from participant mirrors |
| [BETTY](https://pitt-mit-iac.github.io/betty-dataset/) | Public plot and short exports already qualified in v34; complete synchronized raw stint coverage remains unavailable here | Reuse prior evidence. No raw-subset request sent |
| [Constructor](https://github.com/azimsh3r/BoxBoxAI) | Short aligned sensor export, not verified 12-lap stints; data reuse terms unresolved | Retain earlier schema/thermal qualification |
| [Stanford Thunderhill](https://doi.org/10.25740/hh613qz0317) | Already acquired under CC BY-SA 4.0; measured surface temperatures and controls | Retain separate road-vehicle evidence and v34 results; no claim of F1 training benefit |
| [Tyre monitoring](https://github.com/kerzeyc/tire-monitoring-dataset) | Explicit CC BY 4.0, pinned revision and Git blob checks | Acquired 7.8 MB CSV and partitioned all recordings. Internal gas temperature, gauge pressure and speed remain separate observables. No absolute timestamps, lap clocks or provider interpolation mask; strict causal availability is unknown |
| [KIT tyre force DOI](https://radar.kit.edu/radar/en/dataset/p0rr2jc5wmf0drf8) | This DOI is a tyre-force test-bench dataset under CC BY-NC-SA 4.0, **not** the proposed 17.5-hour vehicle log | [Checksummed inspection](../verification/motorsport-kit-force-inspection.json): 60 TYDEX coordinate exports, 32 measurement lineages, 1,858 exported curve rows. Paired H/W views and simulated slalom files remain distinct; no F1 tyre calibration claim |
| [RACECAR](https://registry.opendata.aws/racecar-dataset/) | AWS open-data listing, CC BY-NC 4.0, perception/motion scenarios | Source qualification only; not a demonstrated long-stint tyre-state source |
| [A2RL](https://tum-avs.github.io/A2RL_Dataset_website/) | Perception and multi-car interaction focus, separate research access/terms | Metadata review; no hidden temperature or ERS measurements assumed |
| [FSAE TTC](https://www.millikenresearch.com/fsaettc.html) | Institutional/member data and restricted redistribution/use | No raw acquisition or claim of access |
| [OpenWEC](https://pypi.org/project/openwec/) | Public results; lap/stint/analytics endpoints require a free API key | Catalogue plan only. SDK MIT licensing does not by itself settle all underlying timing-data rights |
| [AssettoCorsaGym](https://huggingface.co/datasets/dasgringuen/assettoCorsaGym) | CC BY 4.0 card; dataset viewer reports heterogeneous CSV schemas | Separate simulation-domain candidate; no blind concatenation or claim of independent controlled stints |
| [Nasim collection](https://huggingface.co/Nasim435/datasets) | Multiple game/vehicle exports with differing stint lengths and schemas | Catalogue and earlier Spa qualification; provider upload is not new physical F1 information |
| [PyFy schema](https://pyfytelemetryf1.github.io/demo/csv-format/) and game parsers | Capture tools and example game data, not new real-world observations | [F1 25 capture pipeline](F125_CAPTURE.md) implemented and protocol-fixture tested. No game owned or actual game recordings acquired; long-stint intervention data still needs collection |
| Formula Dream and MikCil radio | Public archive metadata and prior sparse-window audit | Larger site count does not establish extra timely clips in R041's 131 persistent cases; permitted bulk access and timestamp coverage remain unverified |
| TUM tracks, F1 GeoJSON, F1TENTH, OpenStreetMap, Copernicus and FastF1 circuit metadata | Different coordinate frames, resolutions, eras and underlying geometry lineages | Metadata review; road/terrain elevation is not automatically surveyed circuit elevation or tyre loading |

## Acquisition order

1. Finish the full-stint GRU/RSSM residual comparison on the verified F1
   lake before deciding whether a larger temporal corpus helps this model.
2. Freeze an expanded 2022–2025 event/session training plan against every
   reserved weekend before downloading any new race or practice payload.
   Reuse existing raw timing first. Record regulation era for older or 2026
   data; do not mix it into modern F1 without a declared transfer experiment.
3. Establish F1AUDIO's recorded time origin and permitted research scope.
   Join only confirmed, already opened events and causal car clocks. The
   manifest contains telemetry labels and embedding indices; those labels
   are not independently measured ERS deployment.
4. Obtain appropriate Toyota data permission and an OpenWEC API key if
   those sources are to be acquired. No access request or other message
   has been sent on the user's behalf.
5. Collect independent controlled game stints and qualify continuous
   physical racing recordings. A single long stint is not an independent
   train/test split and cannot establish compound crossover generalization.

## Local commands

```powershell
python -m pip install -e './apex_engine[research-data]'
python research/scripts/prepare_motorsport_lake.py --lake .cache/f1-lake --output .cache/f1-lake-receipt.json
python research/data_acquisition/acquire_tire_monitoring.py --raw .cache/tyre-monitoring --lake .cache/road-sensors --output .cache/road-sensor-receipt.json
python research/scripts/build_motorsport_catalog.py --laps .cache/f1-lake --sensors .cache/road-sensors --database .cache/motorsport.duckdb --output .cache/catalog-receipt.json
```

Queries against the catalogue must retain domain and source identity.
Training folds must additionally exclude the evaluation race and any
source whose rights, clock semantics or measurement provenance do not
support the declared experiment. The catalogue is research infrastructure,
not a declaration of production training authority or R041 completion.
