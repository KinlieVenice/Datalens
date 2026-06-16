"""Chart engine — entity-driven ECharts-ready configs.

Picks a chart per available entity mix: date + measure -> line, category +
measure -> bar. Returns ECharts `option` dicts the frontend can render directly.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import first_role_column, numeric_measure_columns


def run_chart(df: pd.DataFrame, entities: list[dict], column_info: dict) -> dict:
    """Build a small list of ECharts option objects from the entity mix."""
    charts = []
    measures = numeric_measure_columns(df, entities, column_info)
    if not measures:
        return {"charts": charts}
    measure_col = measures[0]

    # date + measure -> line chart of the measure summed per date
    date_col = first_role_column(df, entities, "date")
    if date_col is not None:
        parsed = pd.to_datetime(df[date_col], errors="coerce")
        values = pd.to_numeric(df[measure_col], errors="coerce")
        frame = pd.DataFrame({"k": parsed, "v": values}).dropna()
        if not frame.empty:
            series = frame.groupby("k")["v"].sum().sort_index()
            charts.append(
                {
                    "type": "line",
                    "title": f"{measure_col} over time",
                    "option": {
                        "xAxis": {"type": "category", "data": [str(i.date()) for i in series.index]},
                        "yAxis": {"type": "value"},
                        "series": [{"type": "line", "data": [float(v) for v in series.values]}],
                    },
                }
            )

    # category + measure -> bar chart of the measure summed per category
    category_col = first_role_column(df, entities, "category")
    if category_col is not None:
        values = pd.to_numeric(df[measure_col], errors="coerce")
        frame = pd.DataFrame({"k": df[category_col], "v": values}).dropna()
        if not frame.empty:
            series = frame.groupby("k")["v"].sum().sort_values(ascending=False).head(10)
            charts.append(
                {
                    "type": "bar",
                    "title": f"{measure_col} by {category_col}",
                    "option": {
                        "xAxis": {"type": "category", "data": [str(i) for i in series.index]},
                        "yAxis": {"type": "value"},
                        "series": [{"type": "bar", "data": [float(v) for v in series.values]}],
                    },
                }
            )

    return {"charts": charts}
