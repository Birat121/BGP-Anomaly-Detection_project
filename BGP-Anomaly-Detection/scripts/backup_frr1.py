
import getpass
import shlex
from datetime import datetime
from pathlib import Path

import paramiko

HOST = "192.168.56.106"
USERNAME = "gns3"

ROOT = Path(r"C:\BGP-Anomaly-Detection")

BACKUP_DIR = (
    ROOT / "backups" / "normal_diversity_01"
)

KNOWN_HOSTS = Path.home() / ".ssh" / "known_hosts"


def main():
    print("=== FRR-1 CONFIGURATION BACKUP ===")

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

        # Identify FRR-1
        _, stdout, stderr = client.exec_command(
            "docker ps --format '{{.Names}}'"
        )

        containers = stdout.read().decode().splitlines()
        error = stderr.read().decode()
        status = stdout.channel.recv_exit_status()

        if status != 0:
            raise RuntimeError(error)

        matches = [
            name for name in containers
            if name.startswith("GNS3.FRR-1.")
        ]

        if len(matches) != 1:
            raise RuntimeError(
                f"Expected one FRR-1 container: {matches}"
            )

        container = matches[0]

        print("Found:", container)

        command = (
            f"docker exec {shlex.quote(container)} "
            "vtysh -c 'show running-config'"
        )

        _, stdout, stderr = client.exec_command(
            command,
            timeout=30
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

        if (
            "router bgp 65001" not in config
            or "hostname FRR-1" not in config
        ):
            raise RuntimeError(
                "Unexpected configuration. Backup cancelled."
            )

        BACKUP_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        output = BACKUP_DIR / (
            f"FRR-1_running_{timestamp}.conf"
        )

        with output.open(
            "x", encoding="utf-8"
        ) as file:
            file.write(config)

        print("\n=== BACKUP SUCCESSFUL ===")
        print("File:", output)
        print("Size:", output.stat().st_size, "bytes")

        print("\n=== PREFIX CHECK ===")

        for prefix in [
            "10.10.0.0/24",
            "10.11.0.0/24",
            "10.12.0.0/24",
        ]:
            print(
                prefix,
                "PRESENT" if prefix in config else "ABSENT"
            )

        if warnings.strip():
            print("\nFRR warnings:", warnings.strip())

    except Exception as error:
        print("\nBACKUP FAILED:", error)

    finally:
        client.close()


if __name__ == "__main__":
    main()
