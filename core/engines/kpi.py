"""KPI engine — headline numbers, computed in Python from the validated mapping.

Phase 2 broadens the output to cover the `generic` baseline: per-measure
sum/mean/min/max, distinct counts per category, and date ranges. Identifier
columns are never summed.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import first_role_column, measure_aggregation, numeric_measure_columns
from core.validate_entities import columns_for_role


def run_kpi(df: pd.DataFrame, entities: list[dict], column_info: dict) -> dict:
    """Compute KPIs: record count, measure aggregates, category counts, date ranges."""
    result = {"total_records": int(len(df)), "measures": {}, "categories": {}, "date_ranges": {}}

    for col in numeric_measure_columns(df, entities, column_info):
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if series.empty:
            continue
        q = series.quantile([0.25, 0.5, 0.75, 0.90])
        result["measures"][col] = {
            "count": int(series.count()),
            # The meaningful headline stat for this measure (sum for additive
            # amounts, average/median for rates/ages/etc.) — so the UI/narrative
            # don't lead with a meaningless total.
            "preferred": measure_aggregation(col, entities, column_info),
            "sum": float(series.sum()),
            "mean": float(series.mean()),
            # Distribution / spread — median + percentiles tell the real story on
            # skewed business amounts where the mean alone misleads.
            "median": float(series.median()),
            "std": float(series.std()) if series.count() > 1 else 0.0,
            "min": float(series.min()),
            "p25": float(q.loc[0.25]),
            "p50": float(q.loc[0.50]),
            "p75": float(q.loc[0.75]),
            "p90": float(q.loc[0.90]),
            "max": float(series.max()),
        }

    for col in columns_for_role(entities, "category"):
        if col in df.columns:
            counts = df[col].value_counts()
            result["categories"][col] = {
                "distinct": int(counts.size),
                "top": [{"value": str(k), "count": int(v)} for k, v in counts.head(5).items()],
            }

    for col in columns_for_role(entities, "date"):
        if col in df.columns:
            parsed = pd.to_datetime(df[col], errors="coerce").dropna()
            if not parsed.empty:
                result["date_ranges"][col] = {
                    "min": str(parsed.min().date()),
                    "max": str(parsed.max().date()),
                }

    return result
