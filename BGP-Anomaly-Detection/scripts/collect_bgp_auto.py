
import argparse
import csv
import json
import socket
import time
from datetime import datetime, timezone
from pathlib import Path

HOST = "192.168.56.106"
PORT = 5002
ROOT = Path(r"C:\BGP-Anomaly-Detection\datasets\automated_runs")


def collect_snapshot():
    with socket.create_connection((HOST, PORT), timeout=10) as sock:
        sock.settimeout(2)
        sock.sendall(b"\n")
        time.sleep(0.3)
        sock.sendall(b"show ip bgp json\n")

        chunks = []
        deadline = time.monotonic() + 12

        while time.monotonic() < deadline:
            try:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
            except socket.timeout:
                break

    output = b"".join(chunks).decode(
        "utf-8", errors="replace"
    )

    start = output.find("{")
    if start < 0:
        raise RuntimeError("No BGP JSON found in console response")

    snapshot, _ = json.JSONDecoder().raw_decode(output[start:])

    if snapshot.get("routerId") != "2.2.2.2":
        raise RuntimeError("Unexpected router ID")

    if not isinstance(snapshot.get("routes"), dict):
        raise RuntimeError("Missing BGP routes")

    return snapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--scenario",
        choices=["normal", "route_leak", "prefix_hijack"],
        required=True
    )
    parser.add_argument(
        "--phase",
        choices=["baseline", "attack", "recovery"],
        required=True
    )
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--interval", type=float, default=5.0)
    args = parser.parse_args()

    if args.count < 1 or args.interval < 0:
        parser.error("count must be positive and interval nonnegative")

    run_id = datetime.now(timezone.utc).strftime(
        "run_%Y%m%d_%H%M%S_%f"
    )

    output_dir = ROOT / args.scenario / run_id / args.phase
    output_dir.mkdir(parents=True, exist_ok=False)

    manifest = output_dir / "manifest.csv"

    with manifest.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "filename", "timestamp_utc", "scenario",
            "phase", "router_id", "prefix_count", "path_count"
        ])

        for i in range(args.count):
            timestamp = datetime.now(timezone.utc).isoformat()

            try:
                snapshot = collect_snapshot()
                filename = f"bgp_{i + 1:04d}.json"

                with (output_dir / filename).open(
                    "w", encoding="utf-8"
                ) as output:
                    json.dump(snapshot, output, indent=2)

                writer.writerow([
                    filename, timestamp, args.scenario,
                    args.phase, snapshot["routerId"],
                    snapshot.get("totalRoutes"),
                    snapshot.get("totalPaths")
                ])
                file.flush()

                print(
                    f"[{i + 1}/{args.count}] Saved {filename} "
                    f"| prefixes={snapshot.get('totalRoutes')} "
                    f"| paths={snapshot.get('totalPaths')}"
                )

            except Exception as error:
                print(f"[{i + 1}/{args.count}] ERROR: {error}")

            if i < args.count - 1:
                time.sleep(args.interval)

    print(f"\nCollection finished: {output_dir}")


if __name__ == "__main__":
    main()
