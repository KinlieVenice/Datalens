"""Trend engine — require significance (Phase 2).

A bare slope on a short, noisy monthly series becomes a confident "increasing"
in the executive summary — the exact kind of confidently-wrong output that
destroys trust. So we require:
  - a minimum series length (≥ 6 points) or return `insufficient_data`
  - a slope-significance check before declaring up/down; otherwise `stable`

Significance uses the correlation t-statistic (t = r·√(n−2)/√(1−r²)) with a
fixed critical value ≈ 2.0 (~95%), which avoids a scipy dependency.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from core.engines._util import first_role_column, numeric_measure_columns

_MIN_POINTS = 6
_T_CRITICAL = 2.0


def run_trend(df: pd.DataFrame, entities: list[dict], column_info: dict) -> dict:
    """Aggregate a measure over a date column and report a significant direction."""
    date_col = first_role_column(df, entities, "date")
    measures = numeric_measure_columns(df, entities, column_info)
    if date_col is None or not measures:
        return {"available": False, "reason": "no date + measure pair found"}

    measure_col = measures[0]
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime(df[date_col], errors="coerce"),
            "value": pd.to_numeric(df[measure_col], errors="coerce"),
        }
    ).dropna()
    if frame.empty:
        return {"available": False, "reason": "date/measure could not be parsed"}

    series = frame.groupby("date")["value"].sum().sort_index()
    points = [{"period": str(idx.date()), "value": float(v)} for idx, v in series.items()]

    n = len(series)
    if n < _MIN_POINTS:
        return {
            "available": True,
            "date_column": date_col,
            "measure_column": measure_col,
            "direction": "insufficient_data",
            "n_points": n,
            "points": points,
        }

    x = np.arange(n, dtype=float)
    y = series.to_numpy(dtype=float)
    r = float(np.corrcoef(x, y)[0, 1]) if np.std(y) > 0 else 0.0

    direction = "stable"
    significant = False
    if abs(r) < 1.0:
        t = r * np.sqrt(n - 2) / np.sqrt(1 - r**2)
        if abs(t) > _T_CRITICAL:
            significant = True
            direction = "up" if r > 0 else "down"

    return {
        "available": True,
        "date_column": date_col,
        "measure_column": measure_col,
        "direction": direction,
        "significant": significant,
        "n_points": n,
        "points": points,
    }
