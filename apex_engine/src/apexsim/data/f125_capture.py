"""Lossless local F1 25 UDP capture and versioned player-car decoding.

Wire layout reference: EA Data Output from F1 25 v3. This implements an
interface, not a third-party parser. All observations belong to a game domain.
"""

import json
import math
import struct
from collections import Counter
from pathlib import Path

from apexsim.provenance import file_sha256, write_manifest
from apexsim.research.evidence import check_seal, read_json, seal

HEADER = struct.Struct("<HBBBBBQfIIBB")
ENVELOPE = struct.Struct("<QI")
TELEMETRY = struct.Struct("<HfffBbHBBH4H4B4BH4f4B")
STATUS = struct.Struct("<5B3f2H2BH3Bb3fB3fB")
LAP = struct.Struct("<IIHBHBHBHBfff15BHHBfB")
SIZES = {0: 1349, 1: 753, 2: 1285, 6: 1352, 7: 1239, 10: 1041, 12: 231}
WHEELS = ("rear_left", "rear_right", "front_left", "front_right")
SPEC = "https://forums.ea.com/t5/s/tghpe58374/attachments/tghpe58374/f1-games-game-info-hub-en/61/4/Data%20Output%20from%20F1%2025%20v3.pdf"


class CaptureBudgetReached(ValueError):
    pass


def header(payload):
    if len(payload) < HEADER.size:
        raise ValueError("Truncated game packet header")
    values = HEADER.unpack_from(payload)
    names = ("packet_format", "game_year", "major_version", "minor_version", "packet_version", "packet_id",
             "session_uid", "session_time_s", "frame_id", "overall_frame_id", "player_car_index", "secondary_car_index")
    result = dict(zip(names, values, strict=True))
    if (result["packet_format"] != 2025 or result["game_year"] != 25 or result["packet_version"] != 1
            or not math.isfinite(result["session_time_s"]) or result["player_car_index"] >= 22):
        raise ValueError("Unsupported game packet format, version or identity")
    return result


def decode(payload):
    h = header(payload)
    packet, player = h["packet_id"], h["player_car_index"]
    if packet in SIZES and len(payload) != SIZES[packet]:
        raise ValueError("Game packet size differs from the versioned specification")
    start = HEADER.size
    values = None
    if packet == 6:
        v = TELEMETRY.unpack_from(payload, start+TELEMETRY.size*player)
        values = {"speed_mps": v[0]/3.6, "throttle": v[1], "steering_normalized": v[2], "brake": v[3],
                  "gear": v[5], "rpm": v[6], "drs": v[7],
                  "brake_temperature_degC": dict(zip(WHEELS, v[10:14], strict=True)),
                  "tyre_surface_temperature_degC": dict(zip(WHEELS, v[14:18], strict=True)),
                  "tyre_inner_temperature_degC": dict(zip(WHEELS, v[18:22], strict=True)),
                  "tyre_pressure_native_psi": dict(zip(WHEELS, v[23:27], strict=True)),
                  "pressure_reference": "UNSPECIFIED_GAME_NATIVE"}
    elif packet == 7:
        v = STATUS.unpack_from(payload, start+STATUS.size*player)
        values = {"fuel_in_tank_native": v[5], "fuel_capacity_native": v[6], "fuel_remaining_laps": v[7],
                  "actual_compound_code": v[13], "visual_compound_code": v[14], "tyre_age_laps": v[15],
                  "fia_flag": v[16], "engine_ice_power_w": v[17], "engine_mguk_power_w": v[18],
                  "ers_energy_j": v[19], "ers_mode": v[20], "ers_harvested_k_lap_j": v[21],
                  "ers_harvested_h_lap_j": v[22], "ers_deployed_lap_j": v[23], "network_paused": v[24]}
    elif packet == 2:
        v = LAP.unpack_from(payload, start+LAP.size*player)
        values = {"last_lap_time_s": v[0]/1000, "current_lap_time_s": v[1]/1000,
                  "sector1_time_s": v[2]/1000+v[3]*60, "sector2_time_s": v[4]/1000+v[5]*60,
                  "gap_ahead_s": v[6]/1000+v[7]*60, "lap_distance_m": v[10], "total_distance_m": v[11],
                  "position": v[13], "current_lap_num": v[14], "pit_status": v[15],
                  "pit_stops": v[16], "sector": v[17], "current_lap_invalid": bool(v[18])}
    elif packet == 10:
        v = struct.unpack_from("<4f", payload, start+46*player)
        values = {"tyre_wear_percent": dict(zip(WHEELS, v, strict=True))}
    elif packet == 12:
        car, fitted = payload[start], payload[start+201]
        if car == player:
            values = {"car_index": car, "fitted_tyre_set_index": fitted if fitted < 20 else None}
    elif packet == 1:
        v = struct.unpack_from("<BbbBHBbB", payload, start)
        values = {"weather_code": v[0], "track_temperature_degC": v[1], "air_temperature_degC": v[2],
                  "total_laps": v[3], "track_length_m": v[4], "session_type": v[5], "track_code": v[6], "formula": v[7]}
    elif packet == 0:
        v = struct.unpack_from("<6f6h6f", payload, start+60*player)
        values = {"position_m": list(v[:3]), "velocity_mps": list(v[3:6]),
                  "g_force_lateral": v[12], "g_force_longitudinal": v[13], "g_force_vertical": v[14]}
    return {"header": h, "player_observations": values, "domain": "simulated_racing", "truth": "GAME_REPORTED"}


class CaptureWriter:
    def __init__(self, root, *, fixture=False, maximum_bytes=512*2**20):
        self.root = Path(root)
        if self.root.exists():
            raise FileExistsError("Capture directory already exists")
        self.root.mkdir(parents=True)
        self.raw = (self.root/"datagrams.bin").open("xb")
        self.decoded = (self.root/"observations.jsonl").open("x", encoding="utf-8")
        self.fixture, self.maximum_bytes = fixture, maximum_bytes
        self.bytes, self.packets, self.errors = 0, Counter(), Counter()
        self.segments, self.last = {}, {}

    def append(self, payload, received_ns):
        if len(payload) > 65507 or received_ns <= 0:
            raise ValueError("Invalid datagram size or capture arrival time")
        size = ENVELOPE.size+len(payload)
        if self.bytes+size > self.maximum_bytes:
            raise CaptureBudgetReached("Capture size budget reached")
        self.raw.write(ENVELOPE.pack(received_ns, len(payload))+payload)
        self.bytes += size
        try:
            record = decode(payload)
            h = record["header"]
            uid = str(h["session_uid"])
            prior = self.last.get(uid)
            if prior is not None and h["overall_frame_id"] > prior[0] and h["session_time_s"] < prior[1]-.5:
                self.segments[uid] = self.segments.get(uid, 0)+1
            if prior is None or h["overall_frame_id"] >= prior[0]:
                self.last[uid] = h["overall_frame_id"], h["session_time_s"]
            record.update(received_ns=received_ns, segment=self.segments.get(uid, 0),
                          collection_mode="TEST_FIXTURE" if self.fixture else "UDP_CAPTURE_UNVERIFIED_GAME_ORIGIN")
            self.decoded.write(json.dumps(record, allow_nan=False)+"\n")
            self.packets[str(h["packet_id"])] += 1
        except (ValueError, struct.error) as exc:
            self.errors[str(exc)] += 1

    def finish(self, termination="CALLER_FINISHED"):
        self.raw.close()
        self.decoded.close()
        result = seal({"schema": "apex-f125-udp-capture-v1", "domain": "simulated_racing", "specification": SPEC,
                       "collection_mode": "TEST_FIXTURE" if self.fixture else "UDP_CAPTURE_UNVERIFIED_GAME_ORIGIN",
                       "packet_counts": dict(self.packets), "decode_errors": dict(self.errors), "raw_bytes": self.bytes,
                       "flashback_segments": self.segments, "twelve_lap_coverage_verified": False,
                       "session_uids": sorted(self.last), "termination": termination,
                       "files": {name: file_sha256(self.root/name) for name in ("datagrams.bin", "observations.jsonl")}})
        write_manifest(self.root/"manifest.json", result)
        return result


def replay(root):
    root = Path(root)
    manifest = read_json(root/"manifest.json")
    check_seal(manifest)
    for name, digest in manifest["files"].items():
        if name not in ("datagrams.bin", "observations.jsonl") or file_sha256(root/name) != digest:
            raise ValueError("Game capture integrity mismatch")
    with (root/"datagrams.bin").open("rb") as stream:
        while item := stream.read(ENVELOPE.size):
            if len(item) != ENVELOPE.size:
                raise ValueError("Truncated game capture envelope")
            received_ns, size = ENVELOPE.unpack(item)
            if size > 65507:
                raise ValueError("Invalid stored game datagram size")
            payload = stream.read(size)
            if len(payload) != size:
                raise ValueError("Truncated stored game datagram")
            yield received_ns, payload
