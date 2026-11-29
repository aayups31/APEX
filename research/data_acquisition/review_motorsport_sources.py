"""Inventory public source metadata without downloading racing outcomes or restricted data."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import requests
from apexsim.provenance import write_manifest
from apexsim.research.evidence import seal

SOURCES = [
    ("fastf1", "formula1", "official_f1_live_timing", "https://docs.fastf1.dev/"),
    ("openf1", "formula1", "official_f1_live_timing", "https://openf1.org/docs/"),
    ("f1archive", "formula1", "official_f1_live_timing", "https://f1archive.org/"),
    ("stratlab", "formula1", "official_f1_live_timing", "https://huggingface.co/datasets/VforVitorio/f1-strategy-dataset"),
    ("curated2024", "formula1", "official_f1_live_timing", "https://zenodo.org/records/20061496"),
    ("f1audio", "formula1", "f1_onboard_audio", "https://zenodo.org/records/21186137"),
    ("toyota_gr_cup", "physical_racing", "toyota_gr_cup_can", "https://trddev.com/hackathon-2025/"),
    ("betty", "physical_racing", "betty_sensor_platform", "https://pitt-mit-iac.github.io/betty-dataset/"),
    ("constructor", "physical_racing", "constructor_vehicle", "https://github.com/azimsh3r/BoxBoxAI"),
    ("stanford", "road_vehicle", "stanford_thunderhill", "https://purl.stanford.edu/hh613qz0317"),
    ("racecar", "physical_racing", "racecar_iac", "https://registry.opendata.aws/racecar-dataset/"),
    ("a2rl", "physical_racing", "a2rl_vmax", "https://tum-avs.github.io/A2RL_Dataset_website/"),
    ("openwec", "endurance", "endurance_official_timing", "https://openwec.com/"),
    ("tire_monitoring", "road_vehicle", "kerzeyc_tyre_sensors", "https://github.com/kerzeyc/tire-monitoring-dataset"),
    ("kit_dynamics", "road_vehicle", "kit_vehicle_dynamics", "https://doi.org/10.35097/p0rr2jc5wmf0drf8"),
    ("fsae_ttc", "physical_racing", "calspan_ttc", "https://www.millikenresearch.com/fsaettc.html"),
    ("nasim", "simulated_racing", "multiple_game_exports", "https://huggingface.co/Nasim435/datasets"),
    ("assetto_gym", "simulated_racing", "assetto_corsa", "https://huggingface.co/datasets/dasgringuen/assettoCorsaGym"),
    ("pyfy_samples", "simulated_racing", "ea_f1_game", "https://pyfytelemetryf1.github.io/demo/sample-data/"),
    ("pyfy_schema", "simulated_racing", "ea_f1_game", "https://pyfytelemetryf1.github.io/demo/csv-format/"),
    ("formula_dream_radio", "formula1", "official_f1_team_radio", "https://www.formuladream.app/f1-interactive/tools/team-radio"),
    ("mikcil_radio", "formula1", "official_f1_team_radio", "https://huggingface.co/datasets/MikCil/f1-team-radio"),
    ("f1_udp_esp", "simulated_racing", "ea_f1_game", "https://github.com/MacManley/f1-25-udp"),
    ("f1_udp_alex", "simulated_racing", "ea_f1_game", "https://github.com/Alex-DSGN/F1-25-Telemetry"),
    ("f1_udp_recorder", "simulated_racing", "ea_f1_game", "https://github.com/gustavogasperetti/f1-25-telemetry"),
    ("f1_game_parser", "simulated_racing", "ea_f1_game", "https://github.com/rdgonzaga/f1-game-telemetry"),
    ("iracing_export", "simulated_racing", "iracing", "https://github.com/frborda/FB_iRacing_ibt"),
    ("tum_tracks", "geometry", "tum_racetrack_database", "https://github.com/TUMFTM/racetrack-database"),
    ("f1_geojson", "geometry", "osm_derived_geometry", "https://github.com/bacinger/f1-circuits"),
    ("f1tenth", "geometry", "scaled_racing_maps", "https://github.com/ut-amrl/f1_tracks"),
    ("osm", "geometry", "openstreetmap", "https://www.openstreetmap.org/"),
    ("copernicus", "geometry", "copernicus_dem", "https://dataspace.copernicus.eu/"),
    ("dreamer", "method", "dreamerv3", "https://github.com/danijar/dreamerv3"),
    ("tum_simulation", "method", "tum_race_simulation", "https://github.com/TUMFTM/race-simulation"),
    ("gptireukf", "method", "tum_gptireukf", "https://github.com/TUMFTM/GPTireUKF"),
    *[(f"tracing_{year}", "formula1", "official_f1_live_timing", f"https://github.com/TracingInsights/{year}")
      for year in range(2018, 2027)],
]


def review(source):
    name, domain, lineage, url = source
    record = {"source_id": name, "domain": domain, "measurement_lineage": lineage, "url": url,
              "data_license_review": "UNVERIFIED", "acquisition_authorized_by_inventory": False,
              "outcome_payload_downloaded": False}
    try:
        with requests.get(url, timeout=(10, 15), stream=True) as response:
            content = bytearray()
            for chunk in response.iter_content(65536):
                content.extend(chunk)
                if len(content) >= 2**21:
                    break
            record.update(status_code=response.status_code, resolved_url=response.url,
                          content_sha256=sha256(content).hexdigest(), metadata_bytes=len(content),
                          truncated=len(content)>=2**21)
    except requests.RequestException as exc:
        record.update(error=type(exc).__name__, detail=str(exc)[:300])
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(review, SOURCES))
    result = seal({"schema": "apex-motorsport-source-metadata-inventory-v1", "date": "2026-11-28",
                   "metadata_only": True, "sources": records,
                   "limitations": ["HTTP availability does not establish data access, measurement completeness or reuse permission.",
                                    "Code licenses and dataset rights require separate review before new acquisition."]})
    write_manifest(args.output, result)
    print(f"Inventoried {len(records)} supplied public metadata sources", flush=True)
