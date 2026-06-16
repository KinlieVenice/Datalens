"""Type normalization — the most load-bearing step in the whole system.

Runs BEFORE validation so messy-but-valid columns are recognized as numbers and
dates instead of being rejected as strings:
  - currency symbols (₱$€£¥) and thousands separators stripped
  - percent parsed
  - PH/US comma-period decimals AND European comma-decimals handled
  - date strings (and light Excel-serial support) parsed
  - all-unique integer columns flagged as IDENTIFIERS, not measures

Returns the converted dataframe plus a per-column `column_info` map
({inferred_type, confidence, parse_failure_ratio}) that the validation layer
(§7) and the engines use. If this step gets a type wrong, everything after it is
wrong — so it errs toward leaving a column as-is unless conversion is clean.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

_CURRENCY = re.compile(r"[₱$€£¥]")
# Column-name hints that strongly suggest an identifier.
_ID_NAME = re.compile(r"(?:^|_|\b)(id|no|num|number|code|sku|ref|key)(?:$|_|\b)", re.I)
# Numeric-conversion failures below this ratio still count as a numeric column.
_FAIL_TOLERANCE = 0.10


def _clean_numeric_string(value):
    """Turn one messy numeric string (₱4,000.50 / 4.000,50 / 87%) into a float.

    Returns np.nan when the value isn't numeric. Non-strings pass through.
    """
    if not isinstance(value, str):
        return value
    t = _CURRENCY.sub("", value.strip()).replace(" ", "")
    if t == "":
        return np.nan
    is_percent = t.endswith("%")
    if is_percent:
        t = t[:-1]

    if "," in t and "." in t:
        # Whichever separator comes last is the decimal point.
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")  # European: 4.000,50
        else:
            t = t.replace(",", "")                    # US/PH: 4,000.50
    elif "," in t:
        parts = t.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            t = t.replace(",", ".")  # looks like a decimal comma
        else:
            t = t.replace(",", "")   # thousands separator

    try:
        val = float(t)
    except ValueError:
        return np.nan
    return val / 100.0 if is_percent else val


def _fail_ratio(original: pd.Series, parsed: pd.Series) -> float:
    """Fraction of originally-non-null values that failed to parse."""
    mask = original.notna()
    denom = int(mask.sum())
    if denom == 0:
        return 1.0
    failed = int((parsed.isna() & mask).sum())
    return failed / denom


def _looks_like_id(values: pd.Series, name: str) -> bool:
    """True if an integer column is really an identifier, not a measure.

    Requires all-unique integers, then either an id-ish column name or
    near-sequential values (so a column of distinct amounts isn't misflagged).
    """
    vals = values.dropna()
    if len(vals) < 3 or vals.nunique() != len(vals):
        return False
    if not bool((vals == vals.round()).all()):
        return False
    if _ID_NAME.search(str(name)):
        return True
    span = float(vals.max() - vals.min())
    return span <= len(vals) * 3  # packed roughly sequentially → an ID counter


def _infer_and_convert(df: pd.DataFrame, col) -> dict:
    """Infer one column's real type, converting df[col] in place when clean."""
    s = df[col]

    if pd.api.types.is_datetime64_any_dtype(s):
        return {"inferred_type": "date", "confidence": 1.0, "parse_failure_ratio": 0.0}

    if pd.api.types.is_numeric_dtype(s):
        kind = "id" if _looks_like_id(s, col) else "numeric"
        return {"inferred_type": kind, "confidence": 1.0, "parse_failure_ratio": 0.0}

    # object/string column — try date, then numeric, else categorical.
    parsed_dates = pd.to_datetime(s, errors="coerce", format="mixed")
    date_fail = _fail_ratio(s, parsed_dates)

    num = pd.to_numeric(s.map(_clean_numeric_string), errors="coerce")
    num_fail = _fail_ratio(s, num)

    if date_fail <= _FAIL_TOLERANCE and date_fail <= num_fail:
        df[col] = parsed_dates
        return {"inferred_type": "date", "confidence": 1 - date_fail, "parse_failure_ratio": date_fail}

    if num_fail <= _FAIL_TOLERANCE:
        df[col] = num
        kind = "id" if _looks_like_id(num, col) else "numeric"
        return {"inferred_type": kind, "confidence": 1 - num_fail, "parse_failure_ratio": num_fail}

    # All-unique strings with an id-ish name are identifiers (e.g. SO-1001).
    non_null = s.dropna()
    if _ID_NAME.search(str(col)) and len(non_null) >= 3 and non_null.nunique() == len(non_null):
        return {"inferred_type": "id", "confidence": 0.8, "parse_failure_ratio": 0.0}

    return {
        "inferred_type": "categorical",
        "confidence": 1 - min(date_fail, num_fail),
        "parse_failure_ratio": min(date_fail, num_fail),
    }


def normalize(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Normalize types and return (converted_df, column_info)."""
    df = df.copy()
    column_info = {str(col): _infer_and_convert(df, col) for col in df.columns}
    return df, column_info
