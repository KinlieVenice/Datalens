"""Type normalization — the most load-bearing step in the whole system.

Runs BEFORE validation so messy-but-valid columns are recognized as numbers and
dates instead of being rejected as strings, AND so identifier/date columns are
never mistaken for measures:
  - currency symbols (₱$€£¥) and thousands separators stripped
  - percent parsed
  - PH/US comma-period decimals AND European comma-decimals handled
  - date strings AND Excel-serial dates parsed (incl. by column-name hint)
  - identifier/code columns flagged as IDs even when their values repeat
    (customer_code, so_number, sku, ...), never summed

Returns the converted dataframe plus a per-column `column_info` map
({inferred_type, confidence, parse_failure_ratio}) that the validation layer
(§7) and the engines use. False positives are kept harmless: a name hint only
*triggers* a conversion attempt — the column is relabeled only if the conversion
actually succeeds.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

_CURRENCY = re.compile(r"[₱$€£¥]")
# Strong identifier tokens — essentially never a measure to sum.
_ID_NAME_STRONG = re.compile(r"(?:^|_)(id|code|sku|ref|key|uuid|guid|acct|account)(?:_|$)", re.I)
# Weak identifier tokens — treat as an ID only if the values are also all-unique
# (so a count column like `num_orders` stays a measure).
_ID_NAME_WEAK = re.compile(r"(?:^|_)(no|num|number)(?:_|$)", re.I)
# Date-ish names — trigger a date-parse attempt (string or Excel serial).
_DATE_NAME = re.compile(r"(date|time|timestamp|created|creation|modified|updated|_at)", re.I)

_FAIL_TOLERANCE = 0.10        # numeric/date conversion failures below this still count
_DATE_NAME_TOLERANCE = 0.20   # a name-hinted date is accepted with a bit more slack
_EXCEL_MIN, _EXCEL_MAX = 20000, 80000  # plausible Excel serial range (~1954–2119)


def _info(inferred_type: str, confidence: float, fail_ratio: float, ambiguous: bool = False) -> dict:
    return {
        "inferred_type": inferred_type,
        "confidence": confidence,
        "parse_failure_ratio": fail_ratio,
        # True when the heuristic isn't sure whether a numeric column is a real
        # measure or an identifier — the case worth escalating to the AI (§8.4).
        "ambiguous": ambiguous,
    }


def _measure_ambiguous(values: pd.Series, name: str) -> bool:
    """A numeric column that *might* be an identifier rather than a measure.

    True when values are integers AND the name has a weak id-ish token
    (no/num/number) but the values repeat (so it didn't qualify as an id, yet
    isn't clearly a quantity either). Decimals are clearly measures → never
    ambiguous.
    """
    vals = values.dropna()
    if len(vals) < 3 or not bool((vals == vals.round()).all()):
        return False
    return bool(_ID_NAME_WEAK.search(name))


def _clean_numeric_string(value):
    """Turn one messy numeric string (₱4,000.50 / 4.000,50 / 87%) into a float."""
    if not isinstance(value, str):
        return value
    t = _CURRENCY.sub("", value.strip()).replace(" ", "")
    if t == "":
        return np.nan
    is_percent = t.endswith("%")
    if is_percent:
        t = t[:-1]
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")  # European: 4.000,50
        else:
            t = t.replace(",", "")                    # US/PH: 4,000.50
    elif "," in t:
        parts = t.split(",")
        t = t.replace(",", ".") if (len(parts) == 2 and len(parts[1]) in (1, 2)) else t.replace(",", "")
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
    return int((parsed.isna() & mask).sum()) / denom


def _parse_dates(s: pd.Series):
    """Parse a series as dates — handling Excel serials for numeric columns. None if not date-like."""
    if pd.api.types.is_numeric_dtype(s):
        vals = s.dropna()
        if not vals.empty and float(vals.between(_EXCEL_MIN, _EXCEL_MAX).mean()) >= 0.8:
            return pd.to_datetime(s, unit="D", origin="1899-12-30", errors="coerce")
        return None
    return pd.to_datetime(s, errors="coerce", format="mixed")


def _is_id_name(s: pd.Series, name: str) -> bool:
    """True if the column NAME marks it as an identifier (codes count even if repeated)."""
    if _ID_NAME_STRONG.search(name):
        return True
    if _ID_NAME_WEAK.search(name):
        vals = s.dropna()
        return len(vals) >= 3 and vals.nunique() == len(vals)
    return False


def _looks_like_id_seq(values: pd.Series) -> bool:
    """True for an UNNAMED all-unique, near-sequential integer column (an id counter)."""
    vals = values.dropna()
    if len(vals) < 3 or vals.nunique() != len(vals) or not bool((vals == vals.round()).all()):
        return False
    return float(vals.max() - vals.min()) <= len(vals) * 3


def _infer_and_convert(df: pd.DataFrame, col) -> dict:
    """Infer one column's real type, converting df[col] in place when clean."""
    s = df[col]
    name = str(col)

    if pd.api.types.is_datetime64_any_dtype(s):
        return _info("date", 1.0, 0.0)

    # 1. Name says date → attempt a parse; relabel only if it actually parses.
    if _DATE_NAME.search(name):
        parsed = _parse_dates(s)
        if parsed is not None:
            fail = _fail_ratio(s, parsed)
            if fail <= _DATE_NAME_TOLERANCE:
                df[col] = parsed
                return _info("date", 1 - fail, fail)

    # 2. Name says identifier → never a measure, even if values repeat.
    if _is_id_name(s, name):
        return _info("id", 0.9, 0.0)

    # 3. Already numeric → measure, unless it's an unnamed sequential id.
    if pd.api.types.is_numeric_dtype(s):
        if _looks_like_id_seq(s):
            return _info("id", 1.0, 0.0)
        return _info("numeric", 1.0, 0.0, ambiguous=_measure_ambiguous(s, name))

    # 4. Object column → try date, then numeric, else categorical.
    parsed_dates = pd.to_datetime(s, errors="coerce", format="mixed")
    date_fail = _fail_ratio(s, parsed_dates)
    num = pd.to_numeric(s.map(_clean_numeric_string), errors="coerce")
    num_fail = _fail_ratio(s, num)

    if date_fail <= _FAIL_TOLERANCE and date_fail <= num_fail:
        df[col] = parsed_dates
        return _info("date", 1 - date_fail, date_fail)
    if num_fail <= _FAIL_TOLERANCE:
        df[col] = num
        if _looks_like_id_seq(num):
            return _info("id", 1 - num_fail, num_fail)
        return _info("numeric", 1 - num_fail, num_fail, ambiguous=_measure_ambiguous(num, name))

    # All-unique text (e.g. INV-2001) is an identifier/key, not a category.
    non_null = s.dropna()
    if len(non_null) >= 3 and non_null.nunique() == len(non_null):
        return _info("id", 0.7, 0.0)

    return _info("categorical", 1 - min(date_fail, num_fail), min(date_fail, num_fail))


def normalize(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Normalize types and return (converted_df, column_info)."""
    df = df.copy()
    column_info = {str(col): _infer_and_convert(df, col) for col in df.columns}
    return df, column_info
