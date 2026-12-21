
import getpass
import json
import shlex
from pathlib import Path

import paramiko

# GNS3 VM connection
HOST = "192.168.56.106"
USERNAME = "gns3"
PORT = 22

KNOWN_HOSTS = Path.home() / ".ssh" / "known_hosts"

# Experiment output folder
OUTPUT_DIR = (
    Path(r"C:\BGP-Anomaly-Detection")
    / "datasets"
    / "verified_experiments"
    / "normal_diversity_01"
    / "automation_test"
)

OUTPUT_FILE = OUTPUT_DIR / "bgp_0001.json"


def connect_to_gns3(password):
    client = paramiko.SSHClient()

    client.load_system_host_keys()
    client.load_host_keys(str(KNOWN_HOSTS))
    client.set_missing_host_key_policy(
        paramiko.RejectPolicy()
    )

    client.connect(
        hostname=HOST,
        port=PORT,
        username=USERNAME,
        password=password,
        timeout=15,
        look_for_keys=False,
        allow_agent=False,
    )

    return client


def execute(client, command):
    stdin, stdout, stderr = client.exec_command(
        command,
        timeout=30
    )

    output = stdout.read().decode(
        "utf-8", errors="replace"
    )

    errors = stderr.read().decode(
        "utf-8", errors="replace"
    )

    status = stdout.channel.recv_exit_status()

    if status != 0:
        raise RuntimeError(
            f"Command failed: {errors}"
        )

    return output


def main():
    print("=== AUTOMATED BGP SNAPSHOT COLLECTION ===")

    if not KNOWN_HOSTS.exists():
        raise FileNotFoundError(
            f"SSH known_hosts not found: {KNOWN_HOSTS}"
        )

    if OUTPUT_FILE.exists():
        raise FileExistsError(
            f"Refusing to overwrite: {OUTPUT_FILE}"
        )

    password = getpass.getpass(
        "GNS3 VM SSH password: "
    )

    client = None

    try:
        print("\nConnecting to GNS3 VM...")
        client = connect_to_gns3(password)

        print("Connection successful!")

        # Identify FRR-2 automatically
        containers = execute(
            client,
            "docker ps --format '{{.Names}}'"
        )

        frr2 = [
            name.strip()
            for name in containers.splitlines()
            if "FRR-2" in name
        ]

        if len(frr2) != 1:
            raise RuntimeError(
                f"Expected one FRR-2 container, found: {frr2}"
            )

        container = frr2[0]

        print("FRR-2 container:", container)

        # Read-only BGP JSON collection
        command = (
            f"docker exec {shlex.quote(container)} "
            "vtysh -c 'show ip bgp json'"
        )

        print("\nCollecting BGP routing table...")

        raw_json = execute(client, command)

        # Validate JSON
        data = json.loads(raw_json)

        routes = data.get("routes", {})

        if not isinstance(routes, dict) or not routes:
            raise ValueError(
                "BGP JSON contains no valid routes."
            )

        total_prefixes = len(routes)

        total_paths = sum(
            len(paths)
            for paths in routes.values()
        )

        # Save directly on Windows
        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        OUTPUT_FILE.write_text(
            json.dumps(data, indent=2),
            encoding="utf-8"
        )

        print("\n=== SNAPSHOT VALIDATION ===")
        print("Router ID:", data.get("routerId"))
        print("Local AS:", data.get("localAS"))
        print("Total prefixes:", total_prefixes)
        print("Total paths:", total_paths)
        print("JSON validation: PASSED")

        print("\nSnapshot saved successfully!")
        print("Output:", OUTPUT_FILE)

    except Exception as error:
        print("\nCOLLECTION FAILED")
        print(type(error).__name__, ":", error)

    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    main()
