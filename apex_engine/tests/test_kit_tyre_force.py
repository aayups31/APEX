import hashlib
import io
import tarfile
import zipfile
from pathlib import Path
from runpy import run_path

import pytest


def test_tydex_scales_physical_units_and_refuses_ragged_or_unknown_channels():
    root = Path(__file__).resolve().parents[2]
    parse = run_path(str(root/"research/data_acquisition/inspect_kit_tyre_force.py"))["tydex"]
    fixture = b"**MEASURCHANNELS\n! H axis\nFXH  Longitudinal force  N  1\nLONGSLIP  Slip  %  0.01\n**MEASURDATA\n100  -500\n200  1000\n**END\n"
    result = parse(fixture)
    assert result["rows"] == 2
    assert result["channels"][0]["maximum"] == 200
    assert result["channels"][1]["unit"] == "%"
    assert result["channels"][1]["minimum"] == -5
    assert result["channels"][1]["maximum"] == 10
    assert not result["lap_clock_present"] and not result["dynamic_temperature_present"]
    with pytest.raises(ValueError, match="Malformed"):
        parse(fixture.replace(b"200  1000", b"200"))
    with pytest.raises(ValueError, match="scale"):
        parse(fixture.replace(b"%  0.01", b"%  nan"))
    with pytest.raises(ValueError, match="channel description"):
        parse(fixture.replace(b"LONGSLIP  Slip  %  0.01", b"unknown specification"))


def test_kit_inspection_checks_bagit_and_deduplicates_frames_from_simulation(tmp_path):
    root = Path(__file__).resolve().parents[2]
    inspect = run_path(str(root/"research/data_acquisition/inspect_kit_tyre_force.py"))["inspect"]
    curve = b"**MEASURCHANNELS\nFXH  Force  N  1\n**MEASURDATA\n100\n**END\n"
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as zipped:
        zipped.writestr("Tire properties/TDX H/measurement.TDA", curve)
        zipped.writestr("Tire properties/TDX W/measurement.TDA", curve.replace(b"FXH", b"FXW"))
        zipped.writestr("Slalom course/README.txt", "simulated test fixture")
    files = {"data/dataset/Determination of tire properties - Data.zip": inner.getvalue(),
             "data/descriptive-md/dataset.desc_md.xml": b'<dataset xmlns="urn:test"><controlledRights>CC BY-NC-SA 4.0 Attribution-NonCommercial-ShareAlike</controlledRights></dataset>'}
    manifest = "\n".join(hashlib.md5(body, usedforsecurity=False).hexdigest()+"  "+name for name, body in files.items()).encode()
    files["manifest-md5.txt"] = manifest

    def archive(path):
        with tarfile.open(path, "w") as outer:
            for name, body in files.items():
                member = tarfile.TarInfo("dataset/"+name)
                member.size = len(body)
                outer.addfile(member, io.BytesIO(body))

    path = tmp_path/"fixture.tar"
    archive(path)
    result = inspect(path)
    assert result["coordinate_exports"] == 2 and result["distinct_measurement_lineages"] == 1
    assert result["paired_coordinate_lineages"] == 1
    assert result["separate_simulation_files"][0]["domain"] == "simulated_racing"
    assert not result["r041_training_source"] and not result["commercial_reuse_authorized"]
    files["data/descriptive-md/dataset.desc_md.xml"] += b"tampered"
    archive(path)
    with pytest.raises(ValueError, match="checksum"):
        inspect(path)
