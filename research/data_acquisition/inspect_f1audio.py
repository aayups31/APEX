"""Inspect a bounded F1AUDIO ZIP index and one manifest for already-opened Monza."""

import argparse
import io
import zipfile
from pathlib import Path

import pandas as pd
import requests
from apexsim.data.benchmark_guard import assert_development_event
from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.evidence import check_seal, read_json, seal


class RangeFile(io.RawIOBase):
    def __init__(self, url, size):
        self.url, self.size, self.position, self.fetched = url, size, 0, 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        self.position = offset if whence == 0 else self.position+offset if whence == 1 else self.size+offset
        return self.position

    def read(self, size=-1):
        size = min(self.size-self.position, size if size >= 0 else self.size-self.position)
        if size <= 0:
            return b""
        if size > 4*2**20 or self.fetched+size > 8*2**20:
            raise ValueError("F1AUDIO inspection exceeds bounded metadata budget")
        with requests.get(self.url, headers={"Range": f"bytes={self.position}-{self.position+size-1}"},
                          stream=True, timeout=(15, 30)) as response:
            response.raise_for_status()
            if response.status_code != 206:
                raise ValueError("Server does not support safe range reads")
            data = response.raw.read(size+1)
        if len(data) != size:
            raise ValueError("F1AUDIO range byte count mismatch")
        self.position += len(data)
        self.fetched += len(data)
        return data


def run(raw, cohort_path):
    assert_development_event(2024, 16)
    cohort = read_json(cohort_path)
    check_seal(cohort)
    if "F1_2024_R16" not in cohort["sources"]:
        raise ValueError("Monza is not an already-opened R041 development race")
    raw.mkdir(parents=True, exist_ok=True)
    response = requests.get("https://zenodo.org/api/records/21186137", timeout=30)
    response.raise_for_status()
    metadata = response.json()
    entry = next(f for f in metadata["files"] if "Monza^Italy" in f["key"])
    remote = RangeFile(entry["links"]["self"], entry["size"])
    with zipfile.ZipFile(remote) as archive:
        inventory = [{"path": i.filename, "bytes": i.file_size, "compressed_bytes": i.compress_size} for i in archive.infolist()]
        # Ocon is driver 31 in the existing Monza evaluation panel.
        member = next(i for i in archive.infolist() if "EstebanOcon31" in i.filename
                      and i.filename.endswith("_manifest.parquet") and not Path(i.filename).name.startswith("._"))
        payload = archive.read(member)
    path = raw/"monza-ocon-manifest.parquet"
    if path.exists() and path.read_bytes() != payload:
        raise ValueError("F1AUDIO manifest differs from the prior acquisition")
    path.write_bytes(payload)
    frame = pd.read_parquet(path)
    return seal({"schema": "apex-f1audio-monza-inspection-v1", "dataset_sha256": cohort["content_sha256"],
                 "record": 21186137, "access_right": metadata["metadata"]["access_right"],
                 "license": metadata["metadata"]["license"], "remote_zip_bytes": entry["size"],
                 "downloaded_range_bytes": remote.fetched, "manifest_sha256": file_sha256(path),
                 "manifest_rows": len(frame), "manifest_columns": {k: str(v) for k, v in frame.dtypes.items()},
                 "archive_inventory": inventory, "driver": 31, "event_id": "F1_2024_R16",
                 "audio_features_downloaded": False, "training_reuse_review_complete": False,
                 "raw_data_redistributed": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_manifest(args.output, run(args.raw, args.cohort))
