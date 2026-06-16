"""KPI engine — headline numbers, computed in Python from the validated mapping."""

from __future__ import annotations

import pandas as pd

from core.engines._util import numeric_measure_columns


def run_kpi(df: pd.DataFrame, entities: list[dict]) -> dict:
    """Compute basic KPIs for each numeric measure column.

    Returns total record count plus sum/mean/min/max per measure column.
    Identifier columns (role 'id') are never summed — they aren't measures.
    """
    measures = numeric_measure_columns(df, entities)
    per_column = {}
    for col in measures:
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if series.empty:
            continue
        per_column[col] = {
            "sum": float(series.sum()),
            "mean": float(series.mean()),
            "min": float(series.min()),
            "max": float(series.max()),
            "count": int(series.count()),
        }
    return {"total_records": int(len(df)), "measures": per_column}
