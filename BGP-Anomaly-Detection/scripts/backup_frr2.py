
import getpass
import shlex
from datetime import datetime
from pathlib import Path

import paramiko

HOST = "192.168.56.106"
USERNAME = "gns3"

ROOT = Path(r"C:\BGP-Anomaly-Detection")
BACKUP_DIR = ROOT / "backups" / "normal_diversity_01"
KNOWN_HOSTS = Path.home() / ".ssh" / "known_hosts"


def main():
    print("=== FRR-2 CONFIGURATION BACKUP ===")

    if not KNOWN_HOSTS.exists():
        raise FileNotFoundError(
            f"SSH known_hosts not found: {KNOWN_HOSTS}"
        )

    password = getpass.getpass(
        "GNS3 VM SSH password: "
    )

    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.load_host_keys(str(KNOWN_HOSTS))
    client.set_missing_host_key_policy(
        paramiko.RejectPolicy()
    )

    try:
        client.connect(
            hostname=HOST,
            username=USERNAME,
            password=password,
            timeout=15,
            look_for_keys=False,
            allow_agent=False,
        )

        print("SSH connection successful!")

        # Find the running FRR-2 container
        _, stdout, stderr = client.exec_command(
            "docker ps --format '{{.Names}}'",
            timeout=30,
        )

        containers = stdout.read().decode().splitlines()
        errors = stderr.read().decode()
        status = stdout.channel.recv_exit_status()

        if status != 0:
            raise RuntimeError(errors)

        matches = [
            name.strip()
            for name in containers
            if name.startswith("GNS3.FRR-2.")
        ]

        if len(matches) != 1:
            raise RuntimeError(
                f"Expected one FRR-2 container, found: {matches}"
            )

        container = matches[0]
        print("Found:", container)

        # Retrieve FRR-2's running configuration
        command = (
            f"docker exec {shlex.quote(container)} "
            "vtysh -c 'show running-config'"
        )

        _, stdout, stderr = client.exec_command(
            command,
            timeout=30,
        )

        config = stdout.read().decode(
            "utf-8", errors="replace"
        )
        warnings = stderr.read().decode(
            "utf-8", errors="replace"
        )
        status = stdout.channel.recv_exit_status()

        if status != 0:
            raise RuntimeError(
                f"Configuration retrieval failed: {warnings}"
            )

        # Verify the correct router and neighbours
        required = [
            "hostname FRR-2",
            "router bgp 65002",
            "neighbor 10.0.12.1 remote-as 65001",
            "neighbor 10.0.23.2 remote-as 65003",
            "neighbor 10.0.25.2 remote-as 65005",
        ]

        for item in required:
            if item not in config:
                raise RuntimeError(
                    f"Backup validation failed. Missing: {item}"
                )

        BACKUP_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        output = BACKUP_DIR / (
            f"FRR-2_running_{timestamp}.conf"
        )

        # Create a new file; never overwrite an old backup
        with output.open("x", encoding="utf-8") as file:
            file.write(config)

        print("\n=== BACKUP SUCCESSFUL ===")
        print("File:", output)
        print("Size:", output.stat().st_size, "bytes")

        print("\n=== CONFIGURATION VALIDATION ===")
        print("Hostname: FRR-2")
        print("Local AS: 65002")
        print("Expected BGP neighbours: 3")
        print("Validation: PASSED")

        if warnings.strip():
            print("\nFRR warnings:")
            print(warnings.strip())

    except Exception as error:
        print("\nBACKUP FAILED:", error)

    finally:
        client.close()


if __name__ == "__main__":
    main()
