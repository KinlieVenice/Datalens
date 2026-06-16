"""Anomaly engine — robust by default (Phase 2).

Business amounts are right-skewed, so a plain |z| > 3 over the mean/std
over-flags legitimate large orders (and the mean/std are themselves dragged by
the outliers). Default to the **modified z-score** (median + MAD); when MAD is 0
(many identical values) fall back to **IQR**. The method used is reported
alongside each flag so the choice is visible.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import numeric_measure_columns

_MAD_SCALE = 0.6745  # makes MAD comparable to a standard deviation
_MOD_Z_THRESHOLD = 3.5
_IQR_K = 1.5


def _flag_column(series: pd.Series) -> dict | None:
    """Return an outlier summary for one numeric series, or None if too small."""
    series = series.dropna()
    if series.count() < 4:
        return None

    median = series.median()
    mad = (series - median).abs().median()

    if mad > 0:
        modified_z = _MAD_SCALE * (series - median) / mad
        outliers = series[modified_z.abs() > _MOD_Z_THRESHOLD]
        method = "modified_zscore_mad"
    else:
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            return None
        lower, upper = q1 - _IQR_K * iqr, q3 + _IQR_K * iqr
        outliers = series[(series < lower) | (series > upper)]
        method = "iqr"

    if outliers.empty:
        return None
    return {
        "method": method,
        "count": int(outliers.count()),
        "examples": [float(v) for v in outliers.head(5)],
    }


def run_anomaly(df: pd.DataFrame, entities: list[dict], column_info: dict) -> dict:
    """Flag outliers per measure column using MAD (or IQR fallback)."""
    flagged = []
    for col in numeric_measure_columns(df, entities, column_info):
        summary = _flag_column(pd.to_numeric(df[col], errors="coerce"))
        if summary:
            flagged.append({"column": col, **summary})
    return {"flagged": flagged}
