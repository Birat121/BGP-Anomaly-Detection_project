
import getpass
import json
import shlex
import time
from pathlib import Path

import paramiko

ROOT = Path(r"C:\BGP-Anomaly-Detection")
HOST = "192.168.56.106"
USERNAME = "gns3"
KNOWN_HOSTS = Path.home() / ".ssh" / "known_hosts"

BACKUP = (
    ROOT / "backups" / "normal_diversity_01"
    / "FRR-2_running_20261112_222515_350896.conf"
)

OUTPUT = (
    ROOT / "datasets" / "verified_experiments"
    / "normal_diversity_01" / "automated_best_path_test"
)

PREFIX = "10.30.0.0/24"
NEIGHBOR = "10.0.12.1"
ORIGINAL_HOP = "10.0.23.2"
ALTERNATIVE_HOP = "10.0.12.1"
POLICY = "BGP-NORMAL-TEST"

EXPECTED_NEIGHBORS = {
    "10.0.12.1": 65001,
    "10.0.23.2": 65003,
    "10.0.25.2": 65005,
}

SNAPSHOT_COUNT = 5


def run_ssh(client, command, timeout=45):
    _, stdout, stderr = client.exec_command(
        command, timeout=timeout
    )
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    status = stdout.channel.recv_exit_status()

    if status != 0:
        raise RuntimeError(
            f"Command failed ({status}): {command}\n{out}\n{err}"
        )

    return out, err


def vtysh(client, container, commands):
    command = (
        f"docker exec {shlex.quote(container)} vtysh "
        + " ".join(
            "-c " + shlex.quote(item)
            for item in commands
        )
    )

    out, err = run_ssh(client, command)

    known_warnings = (
        "Can't open configuration file",
        "Configuration file[/etc/frr/frr.conf] processing failure",
    )

    for line in (out + "\n" + err).splitlines():
        line = line.strip()

        if not line or any(
            warning in line for warning in known_warnings
        ):
            continue

        if (
            line.startswith("%")
            or "Unknown command" in line
            or "Invalid input" in line
            or "Error:" in line
        ):
            raise RuntimeError(
                f"FRR command error: {line}"
            )

    return out


def get_config(client, container):
    return vtysh(
        client, container, ["show running-config"]
    )


def get_bgp(client, container):
    data = json.loads(
        vtysh(client, container, ["show ip bgp json"])
    )

    if not isinstance(data.get("routes"), dict):
        raise RuntimeError(
            "Unexpected BGP routing-table JSON"
        )

    return data


def best_entry(data, prefix):
    for entry in data["routes"].get(prefix, []):
        flag = entry.get("bestpath")

        if flag is True or (
            isinstance(flag, dict)
            and flag.get("overall") is True
        ):
            return entry

    return None


def best_hop(data, prefix=PREFIX):
    entry = best_entry(data, prefix)

    if not entry:
        return None

    hops = entry.get("nexthops", [])
    return hops[0].get("ip") if hops else None


def verify_paths(data):
    entries = data["routes"].get(PREFIX, [])

    hops = {
        hop.get("ip")
        for entry in entries
        for hop in entry.get("nexthops", [])
    }

    if (
        len(entries) < 2
        or not {
            ORIGINAL_HOP,
            ALTERNATIVE_HOP,
        }.issubset(hops)
    ):
        raise RuntimeError(
            "Both expected BGP paths are not present"
        )


def verify_other_prefixes(baseline, current):
    if set(baseline["routes"]) != set(current["routes"]):
        raise RuntimeError(
            "The advertised prefix set changed unexpectedly"
        )

    for prefix in baseline["routes"]:
        if prefix == PREFIX:
            continue

        old = best_entry(baseline, prefix)
        new = best_entry(current, prefix)

        if (
            old is None
            or new is None
            or old.get("peerId") != new.get("peerId")
            or old.get("path") != new.get("path")
            or best_hop(baseline, prefix)
            != best_hop(current, prefix)
        ):
            raise RuntimeError(
                f"Unexpected best-path change for {prefix}"
            )

    print("Other prefixes retain their original best paths")


def verify_neighbors(client, container):
    data = json.loads(
        vtysh(
            client,
            container,
            ["show ip bgp summary json"],
        )
    )

    peers = data.get(
        "ipv4Unicast", {}
    ).get("peers")

    if not isinstance(peers, dict):
        raise RuntimeError(
            "Unexpected neighbour-summary JSON"
        )

    for address, remote_as in EXPECTED_NEIGHBORS.items():
        peer = peers.get(address)

        if (
            not isinstance(peer, dict)
            or peer.get("state") != "Established"
            or peer.get("remoteAs") != remote_as
        ):
            raise RuntimeError(
                f"Neighbour not in expected state: {address}"
            )

    print("All three BGP neighbours Established")


def verify_policy_preference(client, container):
    data = json.loads(
        vtysh(
            client,
            container,
            [f"show ip bgp {PREFIX} json"],
        )
    )

    for entry in data.get("paths", []):
        if (
            entry.get("peer", {}).get("peerId")
            != NEIGHBOR
        ):
            continue

        pref = entry.get(
            "locPrf",
            entry.get("localPreference"),
        )

        best = entry.get("bestpath")

        is_best = (
            best is True
            or (
                isinstance(best, dict)
                and best.get("overall") is True
            )
        )

        if pref != 200 or not is_best:
            raise RuntimeError(
                "Policy verification failed: "
                f"local preference={pref}, best={is_best}"
            )

        print(
            "Alternative route has local preference 200 "
            "and is best"
        )
        return

    raise RuntimeError(
        "Alternative route missing in detailed BGP output"
    )


def wait_for_path(
    client,
    container,
    expected,
    timeout=60,
):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        data = get_bgp(client, container)

        if best_hop(data) == expected:
            return data

        time.sleep(2)

    raise RuntimeError(
        f"Timed out waiting for best next hop {expected}"
    )


def save_snapshot(phase, number, data):
    folder = OUTPUT / phase
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / f"bgp_{number:04d}.json"

    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)

    print("Saved:", path)


def apply_policy(client, container):
    print("Applying temporary policy...")

    vtysh(client, container, [
        "configure terminal",
        f"ip prefix-list {POLICY} seq 10 permit {PREFIX}",
        f"route-map {POLICY} permit 10",
        f"match ip address prefix-list {POLICY}",
        "set local-preference 200",
        "exit",
        f"route-map {POLICY} permit 20",
        "exit",
        "router bgp 65002",
        f"neighbor {NEIGHBOR} route-map {POLICY} in",
        "end",
    ])

    config = get_config(client, container)

    for required in (
        f"ip prefix-list {POLICY}",
        f"route-map {POLICY} permit 10",
        f"route-map {POLICY} permit 20",
        f"neighbor {NEIGHBOR} route-map {POLICY} in",
        "set local-preference 200",
    ):
        if required not in config:
            raise RuntimeError(
                "Policy setting not found in running "
                f"configuration: {required}"
            )

    vtysh(
        client,
        container,
        [f"clear ip bgp {NEIGHBOR} soft in"],
    )


def remove_policy(client, container):
    print("Removing temporary policy...")

    vtysh(client, container, [
        "configure terminal",
        "router bgp 65002",
        f"no neighbor {NEIGHBOR} route-map {POLICY} in",
        "exit",
        f"no route-map {POLICY} permit 10",
        f"no route-map {POLICY} permit 20",
        f"no ip prefix-list {POLICY}",
        "end",
    ])

    vtysh(
        client,
        container,
        [f"clear ip bgp {NEIGHBOR} soft in"],
    )


def main():
    print(
        "=== FRR-2 BEST-PATH NORMAL-DIVERSITY EXPERIMENT ==="
    )

    if not BACKUP.is_file():
        print(
            "STOP: expected backup file is missing:",
            BACKUP,
        )
        return

    if OUTPUT.exists():
        print(
            "STOP: experiment output folder already exists:",
            OUTPUT,
        )
        return

    if not KNOWN_HOSTS.is_file():
        print(
            "STOP: SSH known_hosts file is missing:",
            KNOWN_HOSTS,
        )
        return

    password = getpass.getpass(
        "GNS3 VM SSH password: "
    )

    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.load_host_keys(str(KNOWN_HOSTS))
    client.set_missing_host_key_policy(
        paramiko.RejectPolicy()
    )

    container = None
    before = None
    baseline = None
    modification_started = False
    restored = False

    try:
        client.connect(
            hostname=HOST,
            username=USERNAME,
            password=password,
            timeout=15,
            look_for_keys=False,
            allow_agent=False,
        )

        print("SSH connected")

        out, _ = run_ssh(
            client,
            "docker ps --format '{{.Names}}'",
        )

        matches = [
            name
            for name in out.splitlines()
            if name.startswith("GNS3.FRR-2.")
        ]

        if len(matches) != 1:
            raise RuntimeError(
                "Expected one FRR-2 container, "
                f"found: {matches}"
            )

        container = matches[0]
        print("Container:", container)

        before = get_config(client, container)

        saved = BACKUP.read_text(
            encoding="utf-8-sig"
        )

        if (
            saved.strip().replace("\r\n", "\n")
            != before.strip().replace("\r\n", "\n")
        ):
            raise RuntimeError(
                "Live FRR-2 configuration differs "
                "from the saved backup. No changes made."
            )

        print(
            "Backup matches live FRR-2 configuration"
        )

        if (
            "hostname FRR-2" not in before
            or "router bgp 65002" not in before
        ):
            raise RuntimeError(
                "Unexpected router identity/configuration"
            )

        if POLICY in before:
            raise RuntimeError(
                "Test policy already present; "
                "refusing to modify router"
            )

        verify_neighbors(client, container)

        baseline = get_bgp(client, container)
        verify_paths(baseline)

        if best_hop(baseline) != ORIGINAL_HOP:
            raise RuntimeError(
                "Baseline best path is not the "
                "expected original next hop"
            )

        print(
            "Baseline best next hop:",
            best_hop(baseline),
        )

        OUTPUT.mkdir(
            parents=True,
            exist_ok=False,
        )

        (
            OUTPUT / "frr2_before.conf"
        ).write_text(
            before,
            encoding="utf-8",
        )

        save_snapshot(
            "baseline",
            1,
            baseline,
        )

        modification_started = True

        apply_policy(client, container)

        changed = wait_for_path(
            client,
            container,
            ALTERNATIVE_HOP,
        )

        verify_paths(changed)
        verify_neighbors(client, container)
        verify_policy_preference(client, container)
        verify_other_prefixes(baseline, changed)

        print(
            "Temporary best next hop:",
            best_hop(changed),
        )

        for number in range(
            1,
            SNAPSHOT_COUNT + 1,
        ):
            current = get_bgp(
                client,
                container,
            )

            if best_hop(current) != ALTERNATIVE_HOP:
                raise RuntimeError(
                    "Best path changed unexpectedly "
                    "during collection"
                )

            verify_other_prefixes(
                baseline,
                current,
            )

            save_snapshot(
                "policy_change",
                number,
                current,
            )

            if number < SNAPSHOT_COUNT:
                time.sleep(2)

        remove_policy(client, container)

        recovery = wait_for_path(
            client,
            container,
            ORIGINAL_HOP,
        )

        verify_paths(recovery)
        verify_neighbors(client, container)
        verify_other_prefixes(
            baseline,
            recovery,
        )

        after = get_config(
            client,
            container,
        )

        if POLICY in after or after != before:
            raise RuntimeError(
                "Router configuration does not "
                "match its original state"
            )

        save_snapshot(
            "recovery",
            1,
            recovery,
        )

        restored = True

        print(
            "\n=== EXPERIMENT SUCCESSFUL ==="
        )
        print(
            "Original next hop:",
            ORIGINAL_HOP,
        )
        print(
            "Temporary next hop:",
            ALTERNATIVE_HOP,
        )
        print(
            "Recovered next hop:",
            best_hop(recovery),
        )
        print(
            "Configuration restored: YES"
        )
        print("Snapshots: 7")
        print("Output:", OUTPUT)

    except Exception as exc:
        print(
            "\nEXPERIMENT STOPPED:",
            exc,
        )

    finally:
        if (
            modification_started
            and not restored
            and container is not None
        ):
            print(
                "\nAttempting emergency rollback..."
            )

            try:
                remove_policy(
                    client,
                    container,
                )

                recovery = wait_for_path(
                    client,
                    container,
                    ORIGINAL_HOP,
                )

                verify_neighbors(
                    client,
                    container,
                )

                if baseline is not None:
                    verify_other_prefixes(
                        baseline,
                        recovery,
                    )

                after = get_config(
                    client,
                    container,
                )

                if (
                    before is not None
                    and after == before
                ):
                    print(
                        "Rollback confirmed: original "
                        "configuration and best path restored"
                    )
                else:
                    print(
                        "WARNING: rollback not fully verified. "
                        "Inspect FRR-2 manually."
                    )

            except Exception as rollback_exc:
                print(
                    "WARNING: emergency rollback failed:",
                    rollback_exc,
                )
                print(
                    "Do not rerun; inspect FRR-2 manually."
                )

        client.close()


if __name__ == "__main__":
    main()
