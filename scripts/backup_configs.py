#!/usr/bin/env python3
"""
backup_configs.py
Connects via SSH (Netmiko) to Cisco IOS and ASA devices defined in devices.yaml,
archives timestamped running-configs, and logs backup status for cutover/DR readiness.
"""

import os
import sys
from datetime import datetime
from pathlib import Path
import yaml
from netmiko import ConnectHandler, NetmikoTimeoutException, NetmikoAuthenticationException


BASE_DIR = Path(__file__).resolve().parent.parent
INVENTORY_FILE = Path(__file__).resolve().parent / "devices.yaml"
BACKUP_ROOT = BASE_DIR / "configs" / "backups"


def load_inventory(file_path: Path) -> list[dict]:
    with open(file_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data.get("devices", [])


def backup_device(device: dict, username: str, password: str, secret: str, timestamp: str) -> bool:
    hostname = device["hostname"]
    conn_params = {
        "device_type": device["device_type"],
        "host": device["host"],
        "username": username,
        "password": password,
        "secret": secret,
        "timeout": 15,
    }

    backup_dir = BACKUP_ROOT / timestamp
    backup_dir.mkdir(parents=True, exist_ok=True)
    output_file = backup_dir / f"{hostname}_{timestamp}.cfg"

    try:
        print(f"[*] Connecting to {hostname} ({device['host']})...")
        with ConnectHandler(**conn_params) as conn:
            conn.enable()
            running_config = conn.send_command("show running-config")

        with open(output_file, "w", encoding="utf-8") as f:
            f.write(f"! Backup Timestamp: {timestamp} EST\n")
            f.write(f"! Device: {hostname} ({device['host']})\n")
            f.write(running_config)

        print(f"[+] Saved {hostname} config -> {output_file.relative_to(BASE_DIR)}")
        return True

    except NetmikoAuthenticationException:
        print(f"[!] AUTH FAILED: {hostname} ({device['host']}) - Verify credentials.")
    except NetmikoTimeoutException:
        print(f"[!] TIMEOUT: {hostname} ({device['host']}) - Check SSH reachability/ACLs.")
    except Exception as exc:
        print(f"[!] ERROR on {hostname}: {exc}")

    return False


def main() -> None:
    username = os.getenv("NET_USER", "netadmin")
    password = os.getenv("NET_PASS")
    secret = os.getenv("NET_SECRET", password)

    if not password:
        print("Error: Set the NET_PASS environment variable before running.")
        print("Example: export NET_PASS='YourLabPassword'")
        sys.exit(1)

    devices = load_inventory(INVENTORY_FILE)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    success_count = 0

    print(f"=== Starting Network Configuration Backup ({timestamp}) ===")
    for dev in devices:
        if backup_device(dev, username, password, secret, timestamp):
            success_count += 1

    print(f"=== Backup Complete: {success_count}/{len(devices)} devices archived ===")
    if success_count < len(devices):
        sys.exit(1)


if __name__ == "__main__":
    main()
