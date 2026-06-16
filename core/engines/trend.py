"""Trend engine — simplest correct version for Phase 1.

If the data has a date column and a measure column, aggregate the measure over
time and report a naive direction. Phase 2 hardens this with a minimum series
length and a slope-significance check so noise on a short series doesn't become
a confident 'increasing' in the summary.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import first_role_column, numeric_measure_columns


def run_trend(df: pd.DataFrame, entities: list[dict]) -> dict:
    """Aggregate a measure over a date column and report points + direction.

    Returns {"available": False, ...} when there's no usable date+measure pair.
    """
    date_col = first_role_column(df, entities, "date")
    measures = numeric_measure_columns(df, entities)
    if date_col is None or not measures:
        return {"available": False, "reason": "no date + measure pair found"}

    measure_col = measures[0]
    parsed = pd.to_datetime(df[date_col], errors="coerce")
    values = pd.to_numeric(df[measure_col], errors="coerce")
    frame = pd.DataFrame({"date": parsed, "value": values}).dropna()
    if frame.empty:
        return {"available": False, "reason": "date/measure could not be parsed"}

    series = frame.groupby("date")["value"].sum().sort_index()
    points = [{"period": str(idx.date()), "value": float(v)} for idx, v in series.items()]

    direction = "flat"
    if len(series) >= 2:
        if series.iloc[-1] > series.iloc[0]:
            direction = "up"
        elif series.iloc[-1] < series.iloc[0]:
            direction = "down"

    return {
        "available": True,
        "date_column": date_col,
        "measure_column": measure_col,
        "direction": direction,
        "points": points,
    }
