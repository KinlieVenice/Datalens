"""Schema gate — runs AFTER normalization (so ₱4,000 already counts as numeric).

Phase 2 split: a hard structural gate that raises (truly unanalyzable input),
plus a soft signal for "no numeric columns" — which is no longer an error.
A categorical-only file (orders + statuses) is analyzable via counts, so the
pipeline routes it to the `generic` path instead of rejecting it.
"""

from __future__ import annotations

import pandas as pd

from core.metadata import ValidationError


def validate_structure(df: pd.DataFrame) -> None:
    """Raise ValidationError only for input that can't be analyzed at all.

    Rules: must have named columns, at least one row, and not be entirely null.
    """
    if len(df.columns) == 0:
        raise ValidationError("The file has no columns / header row.")
    if len(df) == 0:
        raise ValidationError("The file has no data rows.")
    if df.isna().all().all():
        raise ValidationError("The file has no usable values (everything is empty).")


def _looks_like_data(header: str) -> bool:
    """True if a header cell looks like a data value (number or date) rather than a label."""
    h = header.strip()
    if h.startswith("Unnamed:"):  # pandas' name for a blank header cell
        return True
    try:
        float(h.replace(",", "").replace("₱", "").rstrip("%"))
        return True
    except ValueError:
        pass
    return bool(pd.notna(pd.to_datetime(h, errors="coerce")))


def check_header(df: pd.DataFrame) -> None:
    """Reject a file whose first row is data, not column headers.

    When a user deletes the header row, pandas treats the first *data* row as the
    header. Real headers are text labels; if half or more of them parse as numbers
    or dates, the header row is almost certainly missing.
    """
    cols = [str(c) for c in df.columns]
    if not cols:
        return
    if sum(_looks_like_data(c) for c in cols) / len(cols) >= 0.5:
        raise ValidationError(
            "The first row looks like data, not column headers — please upload a "
            "CSV that includes a header row of column names."
        )


def has_numeric(column_info: dict) -> bool:
    """True if any column normalized to a numeric type (drives generic routing)."""
    return any(info.get("inferred_type") == "numeric" for info in column_info.values())


def has_category(column_info: dict) -> bool:
    """True if any column is categorical — enables count-based analysis."""
    return any(info.get("inferred_type") == "categorical" for info in column_info.values())
