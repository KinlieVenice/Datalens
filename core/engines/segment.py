"""Segmentation & concentration engine — measure *by* category, plus Pareto.

The metric per measure is **dynamic**: `sum` for additive amounts (with a
meaningful share-of-total + Pareto) or `average` for rates/prices/percentages
(no share — a share of an average is meaningless). The aggregation choice comes
from Pass 1 (`measure_aggregations`) or a name heuristic fallback. The goal-
relevant `primary_breakdown` is rendered first and tagged `focus`.

All descriptive — safe to state as fact. Identifier and high-cardinality columns
are skipped so the output stays meaningful and bounded.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import default_aggregation, numeric_measure_columns
from core.limits import MAX_SEGMENT_CARDINALITY
from core.validate_entities import columns_for_role

_TOP_N = 10


def _pareto(sorted_sums: pd.Series, total: float) -> dict:
    """Concentration summary: categories needed for 80%, and the top-3 share."""
    if total <= 0:
        return {"total": float(total), "categories_for_80pct": 0, "top3_share": 0.0}
    cumulative = sorted_sums.cumsum() / total
    categories_for_80 = int((cumulative < 0.8).sum() + 1)
    return {
        "total": float(total),
        "categories_for_80pct": min(categories_for_80, len(sorted_sums)),
        "top3_share": float(sorted_sums.head(3).sum() / total),
    }


def _breakdown(df: pd.DataFrame, category_col: str, measure_col: str, aggregation: str) -> dict | None:
    """One measure-by-category breakdown using the chosen aggregation."""
    frame = pd.DataFrame(
        {"cat": df[category_col], "val": pd.to_numeric(df[measure_col], errors="coerce")}
    ).dropna()
    if frame.empty:
        return None

    if aggregation == "average":
        # Average per category — sorted by average; share/Pareto don't apply.
        grouped = frame.groupby("cat")["val"].agg(["mean", "count"]).sort_values("mean", ascending=False)
        rows = [
            {"value": str(idx), "metric": float(r["mean"]), "count": int(r["count"])}
            for idx, r in grouped.head(_TOP_N).iterrows()
        ]
        return {"aggregation": "average", "metric_label": "Average", "breakdown": rows}

    # Sum — additive, so share-of-total and Pareto are meaningful.
    grouped = frame.groupby("cat")["val"].agg(["sum", "count"]).sort_values("sum", ascending=False)
    total = float(grouped["sum"].sum())
    rows = [
        {
            "value": str(idx),
            "metric": float(r["sum"]),
            "count": int(r["count"]),
            "share": float(r["sum"] / total) if total > 0 else 0.0,
        }
        for idx, r in grouped.head(_TOP_N).iterrows()
    ]
    return {
        "aggregation": "sum",
        "metric_label": "Total",
        "breakdown": rows,
        "pareto": _pareto(grouped["sum"], total),
    }


def run_segment(
    df: pd.DataFrame,
    entities: list[dict],
    column_info: dict,
    aggregations: dict | None = None,
    primary_breakdown: dict | None = None,
) -> dict:
    """Build measure-by-category breakdowns, metric chosen per measure, goal first."""
    aggregations = aggregations or {}
    measures = numeric_measure_columns(df, entities, column_info)
    cat_cols = [c for c in columns_for_role(entities, "category") if c in df.columns]

    focus_dim = (primary_breakdown or {}).get("dimension")
    focus_measure = (primary_breakdown or {}).get("measure")
    # Lead with the goal-relevant dimension.
    if focus_dim in cat_cols:
        cat_cols = [focus_dim] + [c for c in cat_cols if c != focus_dim]

    by_category: dict[str, dict] = {}
    for cat_col in cat_cols:
        distinct = df[cat_col].nunique(dropna=True)
        if distinct > MAX_SEGMENT_CARDINALITY or distinct >= len(df):
            continue  # too many distinct values, or every row unique (an identifier)

        ordered = measures
        if cat_col == focus_dim and focus_measure in measures:
            ordered = [focus_measure] + [m for m in measures if m != focus_measure]

        per_measure = {}
        for measure_col in ordered:
            agg = aggregations.get(measure_col) or default_aggregation(measure_col)
            result = _breakdown(df, cat_col, measure_col, agg)
            if result:
                if cat_col == focus_dim and measure_col == focus_measure:
                    result["focus"] = True
                per_measure[measure_col] = result
        if per_measure:
            by_category[cat_col] = per_measure

    return {"by_category": by_category, "focus": primary_breakdown or None}
