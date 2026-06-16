"""Minimal schema gate for Phase 1.

Reject obviously-unanalyzable input *before* spending an LLM call. This is the
"fail fast" principle: cheap checks up front so we never pay to analyze a
broken file. (The richer gate — run after type normalization, with per-column
null/encoding checks — comes in Phase 2.)
"""

from __future__ import annotations

import pandas as pd

from core.metadata import ValidationError


def validate_schema(df: pd.DataFrame) -> None:
    """Raise ValidationError if the dataframe can't be analyzed.

    Phase 1 rules: must have a header with named columns, at least one row,
    and at least one numeric column (otherwise there's nothing to compute).
    """
    if len(df.columns) == 0:
        raise ValidationError("The file has no columns / header row.")
    if len(df) == 0:
        raise ValidationError("The file has no data rows.")

    numeric_cols = df.select_dtypes(include="number").columns
    if len(numeric_cols) == 0:
        # Phase 2 will route this to a count-based 'generic' analysis instead
        # of rejecting. For the walking skeleton we keep it a hard error.
        raise ValidationError(
            "No numeric columns found — DataLens needs at least one number "
            "column to compute metrics. (Currency/percent parsing arrives in a "
            "later version.)"
        )
