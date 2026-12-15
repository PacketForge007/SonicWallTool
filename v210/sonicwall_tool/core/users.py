import os
import re
from datetime import datetime
import pandas as pd

from sonicwall_tool.config import DEFAULT_PASSWORD
from sonicwall_tool.core.common import (
    load_tabular_file,
    needs_quotes,
    normalize_excel_columns,
    parse_totp_value,
)


def is_valid_password(pwd):
    return (
        len(pwd) >= 8
        and re.search(r"[A-Z]", pwd)
        and re.search(r"[a-z]", pwd)
        and re.search(r"[0-9]", pwd)
        and re.search(r"[^A-Za-z0-9]", pwd)
    )


def generate_user_command(username, password, group_list, totp_enabled=False):
    logs = []

    if not password or pd.isna(password):
        password = DEFAULT_PASSWORD

    quoted_username = f'"{username}"' if needs_quotes(username) else username
    quoted_password = f'"{password}"'
    cmds = [f"user {quoted_username} password {quoted_password}"]

    if totp_enabled:
        cmds.append(f"user {quoted_username}")
        cmds.append("one-time-password totp")
        cmds.append("exit")

    return cmds, logs


def generate_full_script(user_rows):
    all_cmds = []
    logs = []
    group_map = {}

    for index, row in user_rows.iterrows():
        row_number = index + 2  # +2 to account for header and 0-based index

        username = "" if pd.isna(row.get("Username")) else str(row.get("Username")).strip()
        password = "" if pd.isna(row.get("Password")) else str(row.get("Password")).strip()
        raw_groups = "" if pd.isna(row.get("Group")) else str(row.get("Group")).strip()
        raw_totp = row.get("TOTP") if "TOTP" in row else None

        if not username:
            logs.append(f"[Row {row_number}] Skipped: Empty username")
            continue

        if not password:
            logs.append(f"[Row {row_number}] Warning: Empty password for '{username}', using default password")

        totp_enabled, is_valid_totp = parse_totp_value(raw_totp)
        if not is_valid_totp:
            logs.append(
                f"[Row {row_number}] Warning: Unrecognized TOTP value '{str(raw_totp).strip()}' "
                f"for '{username}' (expected Yes/Y or No/N), defaulting to No"
            )

        if isinstance(raw_groups, str):
            group_list = [g.strip() for g in raw_groups.split(",") if g.strip()]
        else:
            group_list = []

        cmds, log = generate_user_command(
            username, password, group_list, totp_enabled=totp_enabled
        )
        logs.extend(log)

        if cmds:
            all_cmds.extend(cmds)

            for grp in group_list:
                group_map.setdefault(grp, []).append(username)

    if all_cmds:
        all_cmds.append("commit")
        all_cmds.append("\n")

    for grp, users in group_map.items():
        unique_users = list(dict.fromkeys(users))
        quoted_grp = f'"{grp}"' if needs_quotes(grp) else grp
        all_cmds.append(f"group {quoted_grp}")
        for user in unique_users:
            quoted_user = f'"{user}"' if needs_quotes(user) else user
            all_cmds.append(f"member {quoted_user}")
        all_cmds.append("exit")

    if group_map:
        all_cmds.append("commit")

    return all_cmds, logs


def process_user_file(input_path, output_folder):
    """Process a single User Excel/CSV file (worker-process safe)."""
    in_fname = os.path.basename(input_path)
    log_entries = []
    try:
        df = load_tabular_file(input_path)
        df = normalize_excel_columns(df, ["Username", "Password", "Group", "TOTP"])
        if "Username" not in df.columns:
            log_entries.append(f"[ERROR] {in_fname}: Missing 'Username' column")
            return {"success": False, "input_path": input_path, "logs": log_entries}

        ts_file = datetime.now().strftime("%Y%m%d_%H%M%S")
        ts_log = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fname = os.path.splitext(in_fname)[0]
        out_fname = f"{fname}_Script_{ts_file}.txt"
        full_out = os.path.join(output_folder, out_fname)

        log_entries.append(f"\nLogs for {in_fname} [{ts_log}]")
        log_entries.append("-" * 70)

        commands, logs = generate_full_script(df)
        log_entries.extend(logs)

        with open(full_out, "w", encoding="utf-8") as f:
            if commands:
                f.write("user local\n")
                for cmd in commands:
                    f.write(cmd + "\n")

        return {"success": True, "input_path": input_path, "logs": log_entries}

    except Exception as e:
        log_entries.append(f"[ERROR] {in_fname}: {e}")
        return {"success": False, "input_path": input_path, "logs": log_entries}