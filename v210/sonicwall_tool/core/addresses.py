import ipaddress
import os
import re
from datetime import datetime
import pandas as pd

from sonicwall_tool.core.common import (
    load_tabular_file,
    needs_quotes,
    normalize_excel_columns,
)


def detect_type(address):
    addr = str(address).strip()
    try:
        if "/" in addr:
            ip_part, mask_part = addr.split("/", 1)
            if (
                re.match(r"^\d+\.\d+\.\d+\.\d+$", mask_part)
                and mask_part == "255.255.255.255"
            ) or mask_part == "32":
                return "host"
            ipaddress.IPv4Network(addr, strict=False)
            return "network"
        ipaddress.IPv4Address(addr)
        return "host"
    except Exception:
        pass

    if re.match(r"^\d+\.\d+\.\d+\.\d+\s*-\s*\d+\.\d+\.\d+\.\d+$", addr):
        return "range"

    try:
        if "/" in addr:
            net6 = ipaddress.IPv6Network(addr, strict=False)
            return "ipv6_host" if net6.prefixlen == 128 else "ipv6_network"
        ipaddress.IPv6Address(addr)
        return "ipv6_host"
    except Exception:
        pass

    if "-" in addr:
        parts = [p.strip() for p in addr.split("-")]
        if len(parts) == 2:
            try:
                ipaddress.IPv6Address(parts[0])
                ipaddress.IPv6Address(parts[1])
                return "ipv6_range"
            except Exception:
                pass

    if re.match(r"^(\*\.)?([A-Za-z0-9-]+\.)+[A-Za-z]{2,}$", addr):
        return "fqdn"
    if re.match(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$", addr):
        return "mac"
    return "unknown"


def generate_address_command(name, address, zone):
    if not address or pd.isna(address) or str(address).strip().lower() == "nan":
        return [], [f"# Skipped {name or 'Unnamed'}: Address is missing"]

    if not zone or pd.isna(zone) or str(zone).strip().lower() == "nan":
        return [], [f"# Skipped {name or address or 'Unnamed'}: Zone is missing"]

    name = (
        name
        if pd.notna(name) and str(name).strip().lower() != "nan" and str(name).strip()
        else address
    )
    quoted_name = f'"{name}"' if needs_quotes(name) else name
    quoted_zone = f'"{zone}"'

    addr_type = detect_type(address)

    if addr_type == "host":
        if "/" in address:
            ip_part, _ = address.split("/", 1)
            ip_part = ip_part.strip()
            return [
                f"address-object ipv4 {quoted_name} host {ip_part} zone {quoted_zone}"
            ], []
        return [
            f"address-object ipv4 {quoted_name} host {address.strip()} zone {quoted_zone}"
        ], []
    elif addr_type == "network":
        net = ipaddress.IPv4Network(address.strip(), strict=False)
        return [
            f"address-object ipv4 {quoted_name} network {net.network_address} /{net.prefixlen} zone {quoted_zone}"
        ], []
    elif addr_type == "range":
        ip1, ip2 = [ip.strip() for ip in address.split("-")]
        return [
            f"address-object ipv4 {quoted_name} range {ip1} {ip2} zone {quoted_zone}"
        ], []
    elif addr_type == "ipv6_host":
        ip_part = address.split("/", 1)[0].strip()
        return [
            f"address-object ipv6 {quoted_name} host {ip_part} zone {quoted_zone}"
        ], []
    elif addr_type == "ipv6_network":
        net6 = ipaddress.IPv6Network(address.strip(), strict=False)
        return [
            f"address-object ipv6 {quoted_name} network {net6.network_address} /{net6.prefixlen} zone {quoted_zone}"
        ], []
    elif addr_type == "ipv6_range":
        ip1, ip2 = [ip.strip() for ip in address.split("-")]
        return [
            f"address-object ipv6 {quoted_name} range {ip1} {ip2} zone {quoted_zone}"
        ], []
    elif addr_type == "fqdn":
        return [
            f"address-object fqdn {quoted_name} domain {address.strip()} zone {quoted_zone}",
            "exit",
        ], []
    elif addr_type == "mac":
        return [
            f"address-object mac {quoted_name} address {address.strip()} zone {quoted_zone}",
            "exit",
        ], []
    else:
        return [], [f"# Skipped {name}: Unknown address format '{address}'"]


def process_address_file(input_path, output_folder):
    """Process a single Address Object Excel/CSV file (worker-process safe)."""
    in_fname = os.path.basename(input_path)
    log_entries = []
    try:
        df = load_tabular_file(input_path)
        df = normalize_excel_columns(df, ["Name", "Address", "Zone", "Group"])
        if not {"Name", "Address", "Zone"}.issubset(df.columns):
            log_entries.append(
                f"[ERROR] {in_fname}: Excel file must contain columns: Name, Address, Zone"
            )
            return {"success": False, "input_path": input_path, "logs": log_entries}

        ts_file = datetime.now().strftime("%Y%m%d_%H%M%S")
        ts_log = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fname = os.path.splitext(in_fname)[0]
        out_fname = f"{fname}_Script_{ts_file}.txt"
        full_out = os.path.join(output_folder, out_fname)

        log_entries.append(f"\nLogs for {in_fname} [{ts_log}]")
        log_entries.append("-" * 70)

        address_groups = {}  # {group_name: set((object_name, object_type))}
        with open(full_out, "w", encoding="utf-8") as f:
            for _, row in df.iterrows():
                name = str(row["Name"]).strip() if pd.notna(row["Name"]) else ""
                addr = str(row["Address"]).strip() if pd.notna(row["Address"]) else ""
                zone = str(row["Zone"]).strip() if pd.notna(row["Zone"]) else ""
                grp_raw = (
                    str(row["Group"]).strip()
                    if "Group" in row and pd.notna(row["Group"])
                    else ""
                )
                groups = [g.strip() for g in grp_raw.split(",") if g.strip()]

                cmds, logs = generate_address_command(name, addr, zone)
                log_entries.extend(logs)

                for cmd in cmds:
                    f.write(cmd + "\n")
                if cmds:
                    f.write("\n")
                    addr_type = detect_type(addr)
                    if addr_type in ("host", "network", "range"):
                        obj_type = "ipv4"
                    elif addr_type in ("ipv6_host", "ipv6_network", "ipv6_range"):
                        obj_type = "ipv6"
                    else:
                        obj_type = addr_type
                    obj_name = name or addr

                    for grp in groups:
                        address_groups.setdefault(grp, set()).add((obj_name, obj_type))

            for grp, members in address_groups.items():
                has_ipv6_group_member = any(
                    obj_type in ("mac", "fqdn", "ipv6")
                    for _, obj_type in members
                )
                grp_type = "ipv6" if has_ipv6_group_member else "ipv4"
                quoted_grp = f'"{grp}"' if needs_quotes(grp) else grp

                f.write(f"address-group {grp_type} {quoted_grp}\n")
                for obj_name, obj_type in sorted(members):
                    quoted_obj = (
                        f'"{obj_name}"' if needs_quotes(obj_name) else obj_name
                    )
                    f.write(f"address-object {obj_type} {quoted_obj}\n")
                f.write("exit\n\n")

        return {"success": True, "input_path": input_path, "logs": log_entries}

    except Exception as e:
        log_entries.append(f"[ERROR] {in_fname}: {e}")
        return {"success": False, "input_path": input_path, "logs": log_entries}