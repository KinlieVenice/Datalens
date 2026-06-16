"""Segmentation & concentration engine — measure *by* category, plus Pareto.

The most business-useful view, and the one a plain min/max/mean report misses:
"revenue by region", "units by product". For each (category × measure) pair it
produces a ranked breakdown with each segment's share of the total, plus a
Pareto summary (how few categories make up 80%, and the top-3 share).

All descriptive — safe to state as fact. Identifier and high-cardinality
columns are skipped so the output stays meaningful and bounded.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import numeric_measure_columns
from core.limits import MAX_SEGMENT_CARDINALITY
from core.validate_entities import columns_for_role

_TOP_N = 10


def _pareto(sorted_sums: pd.Series, total: float) -> dict:
    """Concentration summary: categories needed for 80%, and the top-3 share."""
    if total <= 0:
        return {"total": float(total), "categories_for_80pct": 0, "top3_share": 0.0}
    cumulative = sorted_sums.cumsum() / total
    categories_for_80 = int((cumulative < 0.8).sum() + 1)
    top3_share = float(sorted_sums.head(3).sum() / total)
    return {
        "total": float(total),
        "categories_for_80pct": min(categories_for_80, len(sorted_sums)),
        "top3_share": top3_share,
    }


def _breakdown(df: pd.DataFrame, category_col: str, measure_col: str) -> dict | None:
    """Sum/mean/count of a measure per category, ranked, with shares + Pareto."""
    frame = pd.DataFrame(
        {"cat": df[category_col], "val": pd.to_numeric(df[measure_col], errors="coerce")}
    ).dropna()
    if frame.empty:
        return None

    grouped = frame.groupby("cat")["val"].agg(["sum", "mean", "count"]).sort_values("sum", ascending=False)
    total = float(grouped["sum"].sum())
    rows = [
        {
            "value": str(idx),
            "sum": float(r["sum"]),
            "mean": float(r["mean"]),
            "count": int(r["count"]),
            "share": float(r["sum"] / total) if total > 0 else 0.0,
        }
        for idx, r in grouped.head(_TOP_N).iterrows()
    ]
    return {"breakdown": rows, "pareto": _pareto(grouped["sum"], total)}


def run_segment(df: pd.DataFrame, entities: list[dict], column_info: dict) -> dict:
    """Build measure-by-category breakdowns for every sensible (category, measure) pair."""
    measures = numeric_measure_columns(df, entities, column_info)
    by_category: dict[str, dict] = {}

    for cat_col in columns_for_role(entities, "category"):
        if cat_col not in df.columns:
            continue
        distinct = df[cat_col].nunique(dropna=True)
        if distinct > MAX_SEGMENT_CARDINALITY:
            continue  # too many distinct values to be a meaningful segmentation
        if distinct >= len(df):
            continue  # every row unique → it's an identifier, not a segmentation
        per_measure = {}
        for measure_col in measures:
            result = _breakdown(df, cat_col, measure_col)
            if result:
                per_measure[measure_col] = result
        if per_measure:
            by_category[cat_col] = per_measure

    return {"by_category": by_category}
