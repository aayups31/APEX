"""Record local game telemetry losslessly; an actual game session is required."""

import argparse
import socket
import time
from pathlib import Path

from apexsim.data.f125_capture import CaptureBudgetReached, CaptureWriter

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=20777)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--maximum-mb", type=int, default=512)
    args = parser.parse_args()
    if args.seconds <= 0 or args.maximum_mb <= 0 or not 0 < args.port < 65536:
        parser.error("Capture duration, budget and UDP port must be positive and valid")
    writer = CaptureWriter(args.output, maximum_bytes=args.maximum_mb*2**20)
    termination = "FAILED"
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((args.bind, args.port))
            sock.settimeout(.5)
            stop = time.monotonic()+args.seconds
            while time.monotonic() < stop:
                try:
                    data, _ = sock.recvfrom(65535)
                except TimeoutError:
                    continue
                writer.append(data, time.time_ns())
            termination = "DURATION_LIMIT"
    except CaptureBudgetReached:
        termination = "BYTE_LIMIT"
    except KeyboardInterrupt:
        termination = "USER_INTERRUPT"
    finally:
        result = writer.finish(termination)
        print(f"Saved {sum(result['packet_counts'].values())} decoded game packets; {sum(result['decode_errors'].values())} decode errors")
