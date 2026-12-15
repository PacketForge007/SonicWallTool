import os
from datetime import datetime
import pandas as pd

from sonicwall_tool.core.common import (
    load_tabular_file,
    normalize_excel_columns,
    parse_totp_value,
)


def generate_group_command(group_name, members, row_number=None, totp=None):
    logs = []

    def quote_name(name):
        """
        Wrap name in double quotes if it contains spaces, hyphens, underscores,
        or other non-alphanumeric characters.
        """
        if not name:
            return ""
        name = str(name).strip()
        if any(c in name for c in " -_") or not name.isalnum():
            return f'"{name}"'
        return name

    if (
        not group_name
        or pd.isna(group_name)
        or not str(group_name).strip()
        or str(group_name).strip().lower() == "nan"
    ):
        row_info = f"row {row_number}" if row_number is not None else ""
        logs.append(f"# Skipped {row_info}: Empty group name")
        return [], logs

    totp_enabled, is_valid_totp = parse_totp_value(totp)
    if not is_valid_totp:
        row_info = f"[Row {row_number}] " if row_number is not None else ""
        logs.append(
            f"{row_info}Warning: Unrecognized TOTP value '{str(totp).strip()}' "
            f"for group '{str(group_name).strip()}' (expected Yes/Y or No/N), defaulting to No"
        )

    group_name = quote_name(group_name)
    cmds = [f"group {group_name}"]

    if members and pd.notna(members):
        member_list = [m.strip() for m in str(members).split(",") if m.strip()]
        for m in member_list:
            m_quoted = quote_name(m)
            cmds.append(f"member {m_quoted}")

    if totp_enabled:
        cmds.append("one-time-password totp")

    cmds.append("exit")
    return cmds, logs


def process_group_file(input_path, output_folder):
    """Process a single User Group Excel/CSV file (worker-process safe)."""
    in_fname = os.path.basename(input_path)
    log_entries = []
    try:
        df = load_tabular_file(input_path)
        df = normalize_excel_columns(df, ["Group", "Member", "TOTP"])
        if "Group" not in df.columns:
            log_entries.append(f"[ERROR] {in_fname}: Excel file must contain 'Group' column")
            return {"success": False, "input_path": input_path, "logs": log_entries}

        ts_file = datetime.now().strftime("%Y%m%d_%H%M%S")
        ts_log = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fname = os.path.splitext(in_fname)[0]
        out_fname = f"{fname}_Script_{ts_file}.txt"
        full_out = os.path.join(output_folder, out_fname)

        log_entries.append(f"\nLogs for {in_fname} [{ts_log}]")
        log_entries.append("-" * 70)

        with open(full_out, "w", encoding="utf-8") as f:
            for i, row in df.iterrows():
                group_name = str(row["Group"]).strip() if pd.notna(row["Group"]) else ""
                members = (
                    str(row["Member"]).strip()
                    if "Member" in row and pd.notna(row["Member"])
                    else ""
                )
                totp_val = row["TOTP"] if "TOTP" in row else None
                cmds, logs = generate_group_command(
                    group_name, members, row_number=i + 2, totp=totp_val
                )
                log_entries.extend(logs)
                for cmd in cmds:
                    f.write(cmd + "\n")
                if cmds:
                    f.write("\n")

        return {"success": True, "input_path": input_path, "logs": log_entries}

    except Exception as e:
        log_entries.append(f"[ERROR] {in_fname}: {e}")
        return {"success": False, "input_path": input_path, "logs": log_entries}