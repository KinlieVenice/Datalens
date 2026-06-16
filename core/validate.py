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


def has_numeric(column_info: dict) -> bool:
    """True if any column normalized to a numeric type (drives generic routing)."""
    return any(info.get("inferred_type") == "numeric" for info in column_info.values())
