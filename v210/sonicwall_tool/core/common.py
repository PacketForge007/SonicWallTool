import re
import pandas as pd


def version_tuple(v):
    try:
        return tuple(map(int, v.strip().split(".")))
    except Exception:
        return (0,)


def needs_quotes(s):
    return bool(re.search(r"[\s_\-\W]", str(s)))


def load_tabular_file(file_path):
    """Read Excel (.xlsx/.xls) or CSV (.csv) into a pandas DataFrame."""
    if file_path.lower().endswith(".csv"):
        return pd.read_csv(file_path)
    return pd.read_excel(file_path)


def normalize_excel_columns(df, expected_columns):
    """
    Normalize Excel/CSV column names so matching is:
    - Case-insensitive
    - Leading/trailing whitespace-insensitive
    """
    expected_map = {
        str(column).strip().casefold(): column
        for column in expected_columns
    }

    rename_map = {}
    matched_columns = {}

    for actual_column in df.columns:
        normalized = str(actual_column).strip().casefold()

        if normalized in expected_map:
            canonical = expected_map[normalized]

            if canonical in matched_columns:
                raise ValueError(
                    f"Duplicate Excel columns detected: "
                    f"'{matched_columns[canonical]}' and '{actual_column}' "
                    f"both match '{canonical}'"
                )

            matched_columns[canonical] = actual_column
            rename_map[actual_column] = canonical

    return df.rename(columns=rename_map)


def parse_totp_value(value):
    """
    Parse optional TOTP column values ('yes', 'y', 'no', 'n', or blank).
    Returns (is_enabled: bool, is_valid: bool).
    """
    if value is None or pd.isna(value):
        return False, True

    cleaned = str(value).strip().lower()
    if cleaned in ("", "nan", "none", "no", "n"):
        return False, True
    if cleaned in ("yes", "y"):
        return True, True
    return False, False