"""The accuracy gate — never trust the model's column mapping blindly.

Two checks, both run before any math:
  1. Existence — every mapped column must be a real df column (drops
     hallucinations, so no KeyError downstream).
  2. Type compatibility (Phase 2) — a measure/amount role must map to a column
     that normalized to a numeric type; a date role to a date column. A column
     the normalizer flagged as an identifier can never be a measure. Mismatches
     are dropped rather than computed on an unverified assumption.
"""

from __future__ import annotations

import pandas as pd

# Roles that must map to a numeric column. (Kept in sync with engines._util.)
_MEASURE_ROLES = {"amount", "measure", "value", "revenue", "sales", "price", "total", "cost"}

# Aggregation verbs the engines understand. (Kept in sync with engines._util.)
_AGGREGATIONS = {"sum", "average", "median"}


def validate_entities(classification: dict, df: pd.DataFrame, column_info: dict) -> dict:
    """Drop entities whose column doesn't exist or whose type doesn't fit the role."""
    real_columns = {str(c) for c in df.columns}
    cleaned = dict(classification)
    kept = []
    for e in classification.get("entities", []):
        if not isinstance(e, dict):
            continue
        col, role = e.get("column"), e.get("role")
        if col not in real_columns:
            continue  # existence check
        kind = column_info.get(col, {}).get("inferred_type")
        if role in _MEASURE_ROLES and kind != "numeric":
            continue  # a measure must be numeric (and never an id)
        if role == "date" and kind != "date":
            continue  # a date role must be a real date column
        # Sanitize the untrusted aggregation hint: keep it only on a measure role
        # and only if it's a verb the engines know; otherwise strip it so the
        # resolver falls back to the column-name heuristic.
        if "aggregation" in e and (role not in _MEASURE_ROLES or e.get("aggregation") not in _AGGREGATIONS):
            e = {k: v for k, v in e.items() if k != "aggregation"}
        kept.append(e)
    cleaned["entities"] = kept
    return cleaned


def columns_for_role(entities: list[dict], role: str) -> list[str]:
    """Return the column names mapped to a given role (e.g. 'amount', 'date')."""
    return [e["column"] for e in entities if e.get("role") == role and "column" in e]
