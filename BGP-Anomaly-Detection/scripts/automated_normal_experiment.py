
import getpass
import json
import shlex
import time
from datetime import datetime, timezone
from pathlib import Path

import paramiko

HOST = "192.168.56.106"
USERNAME = "gns3"
TEST_PREFIX = "10.13.0.0/24"

ROOT = Path(r"C:\BGP-Anomaly-Detection")
BACKUP_DIR = ROOT / "backups" / "normal_diversity_01"
DATA_DIR = (
    ROOT / "datasets" / "verified_experiments"
    / "normal_diversity_01" / "automated_prefix_test"
)
KNOWN_HOSTS = Path.home() / ".ssh" / "known_hosts"


def run(client, command):
    _, stdout, stderr = client.exec_command(
        command, timeout=30
    )
    output = stdout.read().decode("utf-8", errors="replace")
    errors = stderr.read().decode("utf-8", errors="replace")
    status = stdout.channel.recv_exit_status()

    if status != 0:
        raise RuntimeError(
            f"Command failed ({status}): {command}\n{errors}"
        )
    return output


def vtysh(client, container, commands):
    args = " ".join(
        f"-c {shlex.quote(cmd)}" for cmd in commands
    )
    return run(
        client,
        f"docker exec {shlex.quote(container)} vtysh {args}"
    )


def get_bgp(client, container):
    data = json.loads(
        vtysh(client, container, ["show ip bgp json"])
    )
    if not isinstance(data.get("routes"), dict):
        raise RuntimeError("Invalid BGP routing JSON")
    return data


def get_config(client, container):
    return vtysh(
        client, container, ["show running-config"]
    )


def connect():
    password = getpass.getpass("GNS3 VM SSH password: ")
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.load_host_keys(str(KNOWN_HOSTS))
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    client.connect(
        HOST,
        username=USERNAME,
        password=password,
        timeout=15,
        look_for_keys=False,
        allow_agent=False,
    )
    return client


def find_routers(client):
    names = run(
        client, "docker ps --format '{{.Names}}'"
    ).splitlines()

    routers = {}
    for number in (1, 2):
        matches = [
            name for name in names
            if name.startswith(f"GNS3.FRR-{number}.")
        ]
        if len(matches) != 1:
            raise RuntimeError(
                f"FRR-{number} not uniquely found: {matches}"
            )
        routers[number] = matches[0]
    return routers


def wait_for_prefix(client, container, present, timeout=45):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        routes = get_bgp(client, container)["routes"]
        if (TEST_PREFIX in routes) == present:
            return
        time.sleep(2)

    raise RuntimeError(
        f"Timed out waiting for prefix present={present}"
    )


def advertise(client, container):
    vtysh(client, container, [
        "configure terminal",
        f"ip route {TEST_PREFIX} Null0",
        "router bgp 65001",
        "address-family ipv4 unicast",
        f"network {TEST_PREFIX}",
        "end",
    ])


def withdraw(client, container):
    vtysh(client, container, [
        "configure terminal",
        "router bgp 65001",
        "address-family ipv4 unicast",
        f"no network {TEST_PREFIX}",
        "exit-address-family",
        f"no ip route {TEST_PREFIX} Null0",
        "end",
    ])


def save_snapshot(client, container, folder, number):
    data = get_bgp(client, container)
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / f"bgp_{number:04d}.json"
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=2)

    print(
        f"Saved {path.name}: "
        f"{len(data['routes'])} prefixes"
    )


def main():
    print("=== AUTOMATED PREFIX EXPERIMENT ===")

    backups = sorted(
        BACKUP_DIR.glob("FRR-1_running_*.conf")
    )
    if not backups:
        raise RuntimeError("FRR-1 backup missing")

    backup_text = backups[-1].read_text(encoding="utf-8")
    if (
        "router bgp 65001" not in backup_text
        or "10.12.0.0/24" not in backup_text
        or TEST_PREFIX in backup_text
    ):
        raise RuntimeError("Backup validation failed")

    if DATA_DIR.exists():
        raise RuntimeError(
            f"Experiment directory already exists: {DATA_DIR}"
        )

    client = None
    change_attempted = False
    recovery_ok = False

    try:
        client = connect()
        routers = find_routers(client)
        r1, r2 = routers[1], routers[2]

        print("FRR-1:", r1)
        print("FRR-2:", r2)

        before_config = get_config(client, r1)
        before = {
            number: get_bgp(client, container)
            for number, container in routers.items()
        }

        if TEST_PREFIX in before_config:
            raise RuntimeError("Test prefix exists in FRR-1 config")

        for number, data in before.items():
            if TEST_PREFIX in data["routes"]:
                raise RuntimeError(
                    f"Test prefix exists on FRR-{number}"
                )

        print("Baseline verified")

        DATA_DIR.mkdir(parents=True, exist_ok=False)
        (DATA_DIR / "frr1_before.conf").write_text(
            before_config, encoding="utf-8"
        )

        save_snapshot(
            client, r2, DATA_DIR / "baseline", 1
        )

        print("\nAdvertising test prefix...")
        change_attempted = True
        advertise(client, r1)
        wait_for_prefix(client, r2, present=True)
        print("FRR-2 received test prefix")

        for number in range(1, 6):
            save_snapshot(
                client, r2,
                DATA_DIR / "prefix_addition", number
            )
            if number < 5:
                time.sleep(2)

        print("\nWithdrawing test prefix...")
        withdraw(client, r1)
        wait_for_prefix(client, r2, present=False)

        # Check original prefix sets on both routers
        for number, container in routers.items():
            current = get_bgp(client, container)["routes"]
            original = before[number]["routes"]
            if set(current) != set(original):
                raise RuntimeError(
                    f"FRR-{number} prefix set not restored"
                )

        after_config = get_config(client, r1)
        if after_config != before_config:
            raise RuntimeError(
                "FRR-1 running configuration differs "
                "from the original"
            )

        recovery_ok = True
        print("Original prefix sets and FRR-1 config restored")

        save_snapshot(
            client, r2, DATA_DIR / "recovery", 1
        )

    finally:
        if client is not None:
            if change_attempted and not recovery_ok:
                print("\nAttempting emergency withdrawal...")
                try:
                    routers = find_routers(client)
                    withdraw(client, routers[1])
                    wait_for_prefix(
                        client, routers[2], present=False
                    )
                    print(
                        "Emergency withdrawal confirmed at FRR-2; "
                        "full recovery still needs verification."
                    )
                except Exception as error:
                    print("EMERGENCY CLEANUP FAILED:", error)

            client.close()

    if not recovery_ok:
        raise RuntimeError("Experiment recovery not verified")

    print("\n=== EXPERIMENT COMPLETED SUCCESSFULLY ===")
    print("Output:", DATA_DIR)


if __name__ == "__main__":
    main()
