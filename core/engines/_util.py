"""Small shared helpers for the engines.

These now use `column_info` (the normalized type map) as the authority on what's
numeric vs an identifier — so an all-unique integer ID is never summed, even if
Pass 1 mislabeled it.
"""

from __future__ import annotations

import re

import pandas as pd

from core.validate_entities import columns_for_role

# Roles that represent a numeric quantity worth aggregating.
MEASURE_ROLES = {"amount", "measure", "value", "revenue", "sales", "price", "total", "cost"}

# Aggregation verbs an engine knows how to compute.
AGGREGATIONS = {"sum", "average", "median"}

# Column-name hints that a measure should be AVERAGED, not summed (summing a
# rate/percentage/price/age/index is meaningless). This is only the LAST-RESORT
# heuristic — used when neither the validated entity nor the spec carried an
# explicit aggregation. The LLM's per-entity `aggregation` is the real authority.
_AVERAGE_HINT = re.compile(
    r"(rate|ratio|percent|pct|price|margin|score|avg|average|mean|discount"
    r"|expectancy|temperature|index|per[ _]?capita|density|gdp)",
    re.I,
)


def default_aggregation(column_name: str) -> str:
    """Heuristic metric for a measure column: 'average' for rate-like names, else 'sum'."""
    name = str(column_name)
    if name.strip().lower() == "age":  # summing ages is meaningless
        return "average"
    return "average" if _AVERAGE_HINT.search(name) else "sum"


def measure_aggregation(column_name: str, entities: list[dict], column_info: dict | None = None) -> str:
    """Resolve how a measure column should be aggregated — the single source of truth.

    Order: the (validated) LLM intent on the matching entity, then the column-name
    heuristic. `entities` is the validated mapping, so any aggregation it still
    carries is already sanitized to a known verb.
    """
    for e in entities or []:
        if isinstance(e, dict) and e.get("column") == column_name:
            agg = e.get("aggregation")
            if agg in AGGREGATIONS:
                return agg
    return default_aggregation(column_name)


def apply_agg(grouped, agg: str):
    """Apply a resolved aggregation verb to a pandas GroupBy (or resampler)."""
    if agg == "average":
        return grouped.mean()
    if agg == "median":
        return grouped.median()
    return grouped.sum()


def numeric_columns(column_info: dict) -> list[str]:
    """Columns whose normalized type is 'numeric' (excludes ids/dates/categories)."""
    return [c for c, info in column_info.items() if info.get("inferred_type") == "numeric"]


def numeric_measure_columns(df: pd.DataFrame, entities: list[dict], column_info: dict) -> list[str]:
    """Numeric measure columns to aggregate.

    Prefer columns the (validated) mapping tagged as a measure role; fall back to
    all numeric columns. Identifier columns are excluded either way.
    """
    numeric = numeric_columns(column_info)
    numeric_set = set(numeric)
    measures = [
        e["column"]
        for e in entities
        if e.get("role") in MEASURE_ROLES and e.get("column") in numeric_set
    ]
    if measures:
        seen: dict[str, None] = {}
        for c in measures:
            seen.setdefault(c, None)
        return list(seen)
    return numeric


def first_role_column(df: pd.DataFrame, entities: list[dict], role: str) -> str | None:
    """First column mapped to `role` that exists in the df, or None."""
    cols = set(df.columns.astype(str))
    for col in columns_for_role(entities, role):
        if col in cols:
            return col
    return None
