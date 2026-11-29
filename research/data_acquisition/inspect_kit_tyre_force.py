"""Qualify the supplied KIT force archive without mixing measured and simulated data."""

import argparse
import hashlib
import io
import math
import re
import tarfile
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.evidence import seal

DOI = "https://doi.org/10.35097/p0rr2jc5wmf0drf8"


def tydex(body):
    text = body.decode("latin-1")
    if "**MEASURCHANNELS" not in text or "**MEASURDATA" not in text or "**END" not in text:
        raise ValueError("Incomplete TYDEX sections")
    header, values = text.split("**MEASURDATA", 1)
    lines = header.split("**MEASURCHANNELS", 1)[1].splitlines()
    channels = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("!"):
            continue
        parts = re.split(r"\s{2,}", line)
        if len(parts) != 4:
            raise ValueError("Unsupported TYDEX channel description")
        name, description, unit, scale = parts
        scale = float(scale)
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError("Invalid TYDEX channel scale")
        channels.append({"name": name, "description": description, "unit": unit, "scale": scale})
    if not channels or len({c["name"] for c in channels}) != len(channels):
        raise ValueError("Invalid TYDEX channel identities")
    rows = [[float(v) for v in line.split()] for line in values.split("**END", 1)[0].splitlines() if line.strip()]
    if not rows or any(len(r) != len(channels) or not all(math.isfinite(v) for v in r) for r in rows):
        raise ValueError("Malformed TYDEX data row")
    ranges = [{**c, "minimum": min(r[i]*c["scale"] for r in rows), "maximum": max(r[i]*c["scale"] for r in rows)}
              for i, c in enumerate(channels)]
    return {"rows": len(rows), "channels": ranges, "absolute_clock_present": False,
            "dynamic_temperature_present": False, "lap_clock_present": False}


def inspect(path):
    # Read in memory; never extract untrusted archive paths to the filesystem.
    if path.stat().st_size > 8*2**20:
        raise ValueError("KIT inspection archive exceeds reviewed size budget")
    with tarfile.open(path) as archive:
        members = archive.getmembers()
        if any(not (m.isfile() or m.isdir()) or m.size > 8*2**20 for m in members) or sum(m.size for m in members) > 16*2**20:
            raise ValueError("Unexpected KIT archive member or expansion budget")
        files = {m.name: archive.extractfile(m).read() for m in members if m.isfile()}
    manifest_path = next(n for n in files if n.endswith("/manifest-md5.txt"))
    prefix = manifest_path.removesuffix("manifest-md5.txt")
    checked = []
    for line in files[manifest_path].decode().splitlines():
        digest, relative = line.split("  ", 1)
        relative = relative.removeprefix("./")
        if ".." in PurePosixPath(relative).parts or relative.startswith("/"):
            raise ValueError("Invalid KIT BagIt manifest path")
        name = prefix+relative
        if hashlib.md5(files[name], usedforsecurity=False).hexdigest() != digest:
            raise ValueError("KIT BagIt payload checksum mismatch")
        checked.append(name)
    metadata = next(body for name, body in files.items() if name.endswith("/dataset.desc_md.xml"))
    description = ElementTree.fromstring(metadata)
    rights = [node.text for node in description.iter() if node.tag.endswith("}controlledRights")]
    if rights != ["CC BY-NC-SA 4.0 Attribution-NonCommercial-ShareAlike"]:
        raise ValueError("KIT data license differs from reviewed NC-SA terms")
    inner = next(body for name, body in files.items() if name.endswith("/Determination of tire properties - Data.zip"))
    with zipfile.ZipFile(io.BytesIO(inner)) as zipped:
        entries = zipped.infolist()
        if sum(e.file_size for e in entries) > 32*2**20:
            raise ValueError("KIT inner expansion budget exceeded")
        curves, simulated = [], []
        for entry in entries:
            if entry.is_dir():
                continue
            name, body = entry.filename, zipped.read(entry)
            digest = hashlib.sha256(body).hexdigest()
            if name.lower().endswith((".tda", ".tdb", ".tdx")):
                axis = "H" if "/TDX H/" in name else "W" if "/TDX W/" in name else None
                if axis is None:
                    raise ValueError("Unknown TYDEX coordinate frame")
                curves.append({"path": name, "sha256": digest, "coordinate_frame": axis,
                               "measurement_lineage": PurePosixPath(name).name, "domain": "physical_vehicle_testbench",
                               "truth": "PROVIDER_PROCESSED_DRUM_CURVATURE_CORRECTED", **tydex(body)})
            elif name.startswith("Slalom course/"):
                simulated.append({"path": name, "sha256": digest, "bytes": len(body), "domain": "simulated_racing"})
    lineage = Counter(c["measurement_lineage"] for c in curves)
    if any(count not in (1, 2) for count in lineage.values()):
        raise ValueError("Repeated KIT measurement exports")
    for name, count in lineage.items():
        if count == 2 and {c["coordinate_frame"] for c in curves if c["measurement_lineage"] == name} != {"H", "W"}:
            raise ValueError("Duplicate KIT export within one coordinate frame")
    return seal({"schema": "apex-kit-tyre-force-inspection-v1", "source": DOI,
                 "source_sha256_lf": hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
                 "archive_sha256": file_sha256(path), "inner_zip_sha256": hashlib.sha256(inner).hexdigest(),
                 "data_license": "CC-BY-NC-SA-4.0", "commercial_reuse_authorized": False,
                 "attribution": {"title": next((n.text for n in description.iter() if n.tag.endswith("}title")), None),
                                 "creators": [n.text for n in description.iter() if n.tag.endswith("}creatorName")],
                                 "contributors": [n.text for n in description.iter() if n.tag.endswith("}contributorName")],
                                 "licence_url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
                                 "changes": "Archive validation and per-curve scaled ranges; no raw curves redistributed."},
                 "bagit_payloads_verified": len(checked), "coordinate_exports": len(curves),
                 "distinct_measurement_lineages": len(lineage), "export_rows": sum(c["rows"] for c in curves),
                 "paired_coordinate_lineages": sum(n == 2 for n in lineage.values()),
                 "unpaired_coordinate_lineages": sorted(name for name, n in lineage.items() if n == 1),
                 "curves": curves, "separate_simulation_files": simulated,
                 "r041_training_source": False, "physical_calibration_claim": False,
                 "limitations": ["Road tyre measurements, not Formula 1 tyres.",
                                 "H/W coordinate exports are paired views, not independent experiments.",
                                 "Reported scale factors are applied; native units and frames are retained.",
                                 "No dynamic tyre temperatures, causal lap clocks or continuous racing stints.",
                                 "No force calibration fitted and no forecasting benefit established."]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, inspect(args.archive))
