
import getpass
from pathlib import Path

import paramiko

# GNS3 VM connection settings
HOST = "192.168.56.106"
USERNAME = "gns3"
PORT = 22

# Windows OpenSSH known_hosts file
KNOWN_HOSTS = Path.home() / ".ssh" / "known_hosts"


def main():
    print("=== GNS3 AUTOMATION: SSH CONNECTION TEST ===")

    if not KNOWN_HOSTS.exists():
        print("SSH known_hosts file not found.")
        print("First connect using Windows OpenSSH:")
        print(f"ssh {USERNAME}@{HOST}")
        print("Verify the host fingerprint before accepting.")
        return

    password = getpass.getpass(
        "Enter GNS3 VM SSH password: "
    )

    client = paramiko.SSHClient()

    # Trust only previously verified SSH host keys.
    client.load_system_host_keys()
    client.load_host_keys(str(KNOWN_HOSTS))
    client.set_missing_host_key_policy(
        paramiko.RejectPolicy()
    )

    try:
        print("\nConnecting to GNS3 VM...")

        client.connect(
            hostname=HOST,
            port=PORT,
            username=USERNAME,
            password=password,
            timeout=15,
            look_for_keys=False,
            allow_agent=False,
        )

        print("SSH connection successful!")

        # Read-only Docker command
        stdin, stdout, stderr = client.exec_command(
            "docker ps --format '{{.Names}}'",
            timeout=15,
        )

        output = stdout.read().decode(
            "utf-8", errors="replace"
        )
        errors = stderr.read().decode(
            "utf-8", errors="replace"
        )
        exit_code = stdout.channel.recv_exit_status()

        if exit_code != 0:
            print("Docker command failed:")
            print(errors)
            return

        print("\n=== RUNNING CONTAINERS ===")
        print(output or "No running containers found.")

        print("Connection test completed successfully!")

    except paramiko.AuthenticationException:
        print("Authentication failed. Check your SSH password.")

    except paramiko.BadHostKeyException:
        print("SSH host key mismatch. Connection rejected.")

    except paramiko.SSHException as error:
        print(f"SSH error: {error}")

    except OSError as error:
        print(f"Connection error: {error}")

    finally:
        client.close()


if __name__ == "__main__":
    main()
