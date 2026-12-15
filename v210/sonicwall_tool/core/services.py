import os
from datetime import datetime
import pandas as pd

from sonicwall_tool.core.common import (
    load_tabular_file,
    needs_quotes,
    normalize_excel_columns,
)


def generate_service_command(name, protocol, port):
    logs = []
    if not name or pd.isna(name) or str(name).strip().lower() == "nan" or not str(name).strip():
        logs.append("# Skipped: Empty service name")
        return [], logs
    if (
        not protocol
        or pd.isna(protocol)
        or str(protocol).strip().lower() == "nan"
        or not str(protocol).strip()
    ):
        logs.append(f"# Skipped {name}: Protocol missing")
        return [], logs
    if not port or pd.isna(port) or str(port).strip().lower() == "nan" or not str(port).strip():
        logs.append(f"# Skipped {name}: Port missing")
        return [], logs

    name = str(name).strip()
    protocol = str(protocol).strip().lower()
    port = str(port).strip()

    valid_protocols = {
        "6over4",
        "ah",
        "eigrp",
        "esp",
        "gre",
        "icmp",
        "icmpv6",
        "icmpv6-custom",
        "igmp",
        "l2tp",
        "ospf",
        "pim",
        "tcp",
        "udp",
    }
    if protocol not in valid_protocols:
        logs.append(f"# Skipped {name}: Invalid protocol '{protocol}'")
        return [], logs

    if "-" in port:
        parts = port.split("-")
        if len(parts) != 2:
            logs.append(f"# Skipped {name}: Invalid port range '{port}'")
            return [], logs
        p_start, p_end = parts[0].strip(), parts[1].strip()
        if not p_start.isdigit() or not p_end.isdigit():
            logs.append(
                f"# Skipped {name}: Port range contains non-numeric values '{port}'"
            )
            return [], logs
        start_num, end_num = int(p_start), int(p_end)
        if not (1 <= start_num <= end_num <= 65535):
            logs.append(f"# Skipped {name}: Port range out of bounds '{port}'")
            return [], logs
        quoted_names = f'"{name}"' if needs_quotes(name) else name
        cmd = f"service-object {quoted_names} {protocol} {p_start} {p_end}"
    else:
        if not port.isdigit():
            logs.append(f"# Skipped {name}: Invalid port '{port}'")
            return [], logs

        port_num = int(port)
        if not (1 <= port_num <= 65535):
            logs.append(f"# Skipped {name}: Port out of range '{port}'")
            return [], logs

        quoted_names = f'"{name}"' if needs_quotes(name) else name
        cmd = f"service-object {quoted_names} {protocol} {port} {port}"

    return [cmd], logs


def process_service_file(input_path, output_folder):
    """Process a single Service Object Excel/CSV file (worker-process safe)."""
    in_fname = os.path.basename(input_path)
    log_entries = []
    try:
        df = load_tabular_file(input_path)
        df = normalize_excel_columns(df, ["Name", "Protocol", "Port", "Group"])
        required_cols = {"Name", "Protocol", "Port"}
        if not required_cols.issubset(df.columns):
            log_entries.append(
                f"[ERROR] {in_fname}: Excel file must contain columns: {', '.join(required_cols)}"
            )
            return {"success": False, "input_path": input_path, "logs": log_entries}

        ts_file = datetime.now().strftime("%Y%m%d_%H%M%S")
        ts_log = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fname = os.path.splitext(in_fname)[0]
        out_fname = f"{fname}_Script_{ts_file}.txt"
        full_out = os.path.join(output_folder, out_fname)

        log_entries.append(f"\nLogs for {in_fname} [{ts_log}]")
        log_entries.append("-" * 70)

        service_groups = {}
        with open(full_out, "w", encoding="utf-8") as f:
            for _, row in df.iterrows():
                name = str(row["Name"]).strip() if pd.notna(row["Name"]) else ""
                protocol = (
                    str(row["Protocol"]).strip() if pd.notna(row["Protocol"]) else ""
                )
                port = str(row["Port"]).strip() if pd.notna(row["Port"]) else ""
                grp_raw = (
                    str(row["Group"]).strip()
                    if "Group" in row and pd.notna(row["Group"])
                    else ""
                )
                groups = [g.strip() for g in grp_raw.split(",") if g.strip()]

                cmds, logs = generate_service_command(name, protocol, port)
                log_entries.extend(logs)

                for cmd in cmds:
                    f.write(cmd + "\n")
                if cmds:
                    f.write("\n")
                    for grp in groups:
                        service_groups.setdefault(grp, set()).add(name)

            for grp, members in service_groups.items():
                quoted_grp = f'"{grp}"' if needs_quotes(grp) else grp
                f.write(f"service-group {quoted_grp}\n")
                for svc in sorted(members):
                    quoted_svc = f'"{svc}"' if needs_quotes(svc) else svc
                    f.write(f"service-object {quoted_svc}\n")
                f.write("exit\n\n")

        return {"success": True, "input_path": input_path, "logs": log_entries}

    except Exception as e:
        log_entries.append(f"[ERROR] {in_fname}: {e}")
        return {"success": False, "input_path": input_path, "logs": log_entries}