import os
import re
from datetime import datetime
import pandas as pd

from sonicwall_tool.core.common import load_tabular_file, normalize_excel_columns


def normalize_mac(mac):
    if pd.isna(mac):
        return ""
    mac = str(mac).lower()
    mac = re.sub(r"[^a-f0-9]", "", mac)
    if len(mac) != 12:
        return ""
    return ":".join(mac[i : i + 2] for i in range(0, 12, 2))


def parse_dns(dns_str):
    return [ip.strip() for ip in str(dns_str).split(",") if ip.strip()]


def format_name(name):
    if re.search(r"[^A-Za-z0-9]", str(name)):
        return f'"{name}"'
    return str(name)


def generate_dhcp_cli_script(df, log_lines):
    cli_lines = ["dhcp-server\n"]
    required_cols = ["Name", "MAC", "IP", "Mask", "GW", "DNS"]

    for index, row in df.iterrows():
        missing = [
            c
            for c in required_cols
            if c not in row or pd.isna(row[c]) or str(row[c]).strip() == ""
        ]
        if missing:
            log_lines.append(
                f"[Row {index + 2}] Skipped: Missing {', '.join(missing)}"
            )
            continue

        mac = normalize_mac(row["MAC"])
        if not mac:
            log_lines.append(f"[Row {index + 2}] Skipped: Invalid MAC address")
            continue

        cli_lines.extend(
            [
                f"scope static {row['IP']} {mac}",
                f"name {format_name(row['Name'])}",
                f"netmask {row['Mask']}",
                f"default-gateway {row['GW']}",
            ]
        )

        dns = parse_dns(row["DNS"])
        if len(dns) > 0:
            cli_lines.append(f"dns server static primary {dns[0]}")
        if len(dns) > 1:
            cli_lines.append(f"dns server static secondary {dns[1]}")
        if len(dns) > 2:
            cli_lines.append(f"dns server static tertiary {dns[2]}")

        cli_lines.append("enable\nexit\n")

    return "\n".join(cli_lines)


def process_dhcp_file(input_path, output_folder):
    """Process a single DHCP Static Reservation Excel/CSV file (worker-process safe)."""
    in_fname = os.path.basename(input_path)
    log_entries = []
    try:
        df = load_tabular_file(input_path)
        df = normalize_excel_columns(df, ["Name", "MAC", "IP", "Mask", "GW", "DNS"])

        ts_file = datetime.now().strftime("%Y%m%d_%H%M%S")
        ts_log = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fname = os.path.splitext(in_fname)[0]
        out_fname = os.path.join(output_folder, f"{fname}_Script_{ts_file}.txt")

        log_entries.append(f"\nLogs for {in_fname} [{ts_log}]")
        log_entries.append("-" * 70)

        row_logs = []
        script = generate_dhcp_cli_script(df, row_logs)

        with open(out_fname, "w", encoding="utf-8") as f:
            f.write(script)

        log_entries.extend(row_logs)
        return {"success": True, "input_path": input_path, "logs": log_entries}

    except Exception as e:
        log_entries.append(f"[ERROR] {in_fname}: {e}")
        return {"success": False, "input_path": input_path, "logs": log_entries}