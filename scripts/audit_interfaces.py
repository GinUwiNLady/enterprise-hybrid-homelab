#!/usr/bin/env python3
"""
audit_interfaces.py
Captures pre-cutover, post-cutover, or rollback verification snapshots across Cisco IOS
routers/switches and ASA firewalls (Interfaces, HSRP, OSPF, EtherChannel, and IPsec VPNs).
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path
import yaml
from netmiko import ConnectHandler, NetmikoTimeoutException, NetmikoAuthenticationException


BASE_DIR = Path(__file__).resolve().parent.parent
INVENTORY_FILE = Path(__file__).resolve().parent / "devices.yaml"
REPORT_DIR = BASE_DIR / "docs" / "audit_snapshots"

COMMANDS_BY_ROLE = {
    "router": [
        "show ip interface brief",
        "show standby brief",
        "show ip ospf neighbor",
        "show ip route summary",
    ],
    "switch": [
        "show ip interface brief",
        "show interfaces trunk",
        "show etherchannel summary",
        "show spanning-tree summary",
    ],
    "firewall": [
        "show interface ip brief",
        "show crypto ikev2 sa",
        "show crypto ipsec sa",
        "show failover",
    ],
}


def load_inventory(file_path: Path) -> list[dict]:
    with open(file_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data.get("devices", [])


def audit_device(device: dict, username: str, password: str, secret: str) -> str:
    hostname = device["hostname"]
    role = device.get("role", "router")
    commands = COMMANDS_BY_ROLE.get(role, ["show ip interface brief"])

    conn_params = {
        "device_type": device["device_type"],
        "host": device["host"],
        "username": username,
        "password": password,
        "secret": secret,
        "timeout": 15,
    }

    report_lines = [
        f"\n{'=' * 70}",
        f"DEVICE: {hostname} | IP: {device['host']} | ROLE: {role.upper()}",
        f"{'=' * 70}",
    ]

    try:
        print(f"[*] Auditing {hostname} ({role})...")
        with ConnectHandler(**conn_params) as conn:
            conn.enable()
            for cmd in commands:
                output = conn.send_command(cmd)
                report_lines.append(f"\n--- Command: {cmd} ---")
                report_lines.append(output.strip())

        print(f"[+] Audit completed for {hostname}")

    except (NetmikoAuthenticationException, NetmikoTimeoutException) as exc:
        err_msg = f"[!] CONNECTION FAILED for {hostname}: {exc}"
        print(err_msg)
        report_lines.append(err_msg)
    except Exception as exc:
        err_msg = f"[!] UNEXPECTED ERROR for {hostname}: {exc}"
        print(err_msg)
        report_lines.append(err_msg)

    return "\n".join(report_lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Network Cutover & Failover Audit Tool")
    parser.add_argument(
        "--mode",
        choices=["pre-cutover", "post-cutover", "rollback-verify"],
        default="post-cutover",
        help="Cutover phase label for the generated snapshot report",
    )
    args = parser.parse_args()

    username = os.getenv("NET_USER", "netadmin")
    password = os.getenv("NET_PASS")
    secret = os.getenv("NET_SECRET", password)

    if not password:
        print("Error: Set the NET_PASS environment variable before running.")
        sys.exit(1)

    devices = load_inventory(INVENTORY_FILE)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_file = REPORT_DIR / f"audit_{args.mode}_{timestamp}.txt"

    full_report = [
        f"NETWORK INFRASTRUCTURE AUDIT REPORT ({args.mode.upper()})",
        f"Generated: {timestamp} EST",
    ]

    for dev in devices:
        full_report.append(audit_device(dev, username, password, secret))

    with open(report_file, "w", encoding="utf-8") as f:
        f.write("\n".join(full_report))

    print(f"\n=== Audit Snapshot Saved -> {report_file.relative_to(BASE_DIR)} ===")


if __name__ == "__main__":
    main()
