"""Anomaly engine — simplest correct version for Phase 1 (plain z-score).

Flags values more than 3 standard deviations from the mean, per measure column.
NOTE: business amounts are right-skewed, so plain z-score over-flags large
legitimate orders — Phase 2 switches the default to median + MAD (modified
z-score) / IQR. We report the method used so the swap is visible.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import numeric_measure_columns


def run_anomaly(df: pd.DataFrame, entities: list[dict]) -> dict:
    """Flag outliers per measure column using a plain |z| > 3 rule."""
    flagged = []
    for col in numeric_measure_columns(df, entities):
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if series.count() < 3 or series.std(ddof=0) == 0:
            continue
        z = (series - series.mean()) / series.std(ddof=0)
        outliers = series[z.abs() > 3]
        if not outliers.empty:
            flagged.append(
                {
                    "column": col,
                    "count": int(outliers.count()),
                    "examples": [float(v) for v in outliers.head(5)],
                }
            )
    return {"method": "zscore_3", "flagged": flagged}
