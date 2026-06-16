"""Small shared helpers for the engines."""

from __future__ import annotations

import pandas as pd

from core.validate_entities import columns_for_role

# Roles that represent a numeric quantity worth aggregating.
MEASURE_ROLES = {"amount", "measure", "value", "revenue", "sales", "price", "total", "cost"}


def numeric_measure_columns(df: pd.DataFrame, entities: list[dict]) -> list[str]:
    """Columns that are both mapped to a measure-like role AND numeric in the df.

    Falls back to all numeric columns if the mapping named none — so a report
    still has something to show even when Pass 1 was vague.
    """
    numeric = set(df.select_dtypes(include="number").columns.astype(str))
    measures = [
        c
        for e in entities
        if e.get("role") in MEASURE_ROLES
        for c in [e.get("column")]
        if c in numeric
    ]
    if measures:
        # Preserve order, drop dupes.
        seen: dict[str, None] = {}
        for c in measures:
            seen.setdefault(c, None)
        return list(seen)
    return list(numeric)


def first_role_column(df: pd.DataFrame, entities: list[dict], role: str) -> str | None:
    """First column mapped to `role` that exists in the df, or None."""
    for col in columns_for_role(entities, role):
        if col in df.columns.astype(str):
            return col
    return None
