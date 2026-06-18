"""Chart engine — the AI designs the charts, Python validates + computes + renders.

Pass 1 returns chart specs (type + x + series). The model picks the chart TYPE
that fits the data and goal; Python validates the untrusted spec against the real
dataframe, computes the data in pandas, and emits ready-to-render ECharts options
with shared styling. Falls back to sensible defaults when the AI gives none.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import (
    default_aggregation,
    first_role_column,
    numeric_columns,
    numeric_measure_columns,
)

_PALETTE = ["#2456c7", "#26a69a", "#ef6c00", "#7e57c2", "#c0392b", "#00897b", "#fbc02d", "#5c6bc0"]
_TOP_N = 12
_MAX_CHARTS = 5
_LINE_TYPES = {"line", "area"}
_BAR_TYPES = {"bar", "grouped_bar", "stacked_bar"}
_ALLOWED = _LINE_TYPES | _BAR_TYPES | {"pie", "scatter"}


def _norm_agg(value) -> str:
    return value if value in ("sum", "average") else "sum"


def _base_option() -> dict:
    """Shared styling applied to every chart."""
    return {
        "color": _PALETTE,
        "tooltip": {"trigger": "axis"},
        "legend": {"top": 0},
        "grid": {"left": 48, "right": 24, "top": 36, "bottom": 36, "containLabel": True},
    }


def _agg_series(df: pd.DataFrame, keys, col: str, agg: str) -> pd.Series:
    v = pd.to_numeric(df[col], errors="coerce").groupby(keys)
    return v.sum() if agg == "sum" else v.mean()


def _categories_and_series(df, x, series_specs, x_is_date):
    """Aggregate each series over x → (category labels, [{label, data[]}])."""
    keys = pd.to_datetime(df[x], errors="coerce") if x_is_date else df[x]
    aggs = {
        (s.get("label") or s["column"]): _agg_series(df, keys, s["column"], _norm_agg(s.get("aggregation")))
        for s in series_specs
    }
    frame = pd.DataFrame(aggs).dropna(how="all")
    if frame.empty:
        return [], []
    if x_is_date:
        frame = frame.sort_index()
        cats = [str(i.date()) if hasattr(i, "date") else str(i) for i in frame.index]
    else:
        frame = frame.sort_values(frame.columns[0], ascending=False).head(_TOP_N)
        cats = [str(i) for i in frame.index]
    series = [
        {"label": label, "data": [None if pd.isna(v) else float(v) for v in frame[label].tolist()]}
        for label in frame.columns
    ]
    return cats, series


def _pie_data(df, x, series_spec):
    s = _agg_series(df, df[x], series_spec["column"], _norm_agg(series_spec.get("aggregation")))
    s = s.dropna().sort_values(ascending=False)
    if s.empty:
        return []
    data = [{"name": str(i), "value": float(v)} for i, v in s.head(_TOP_N).items()]
    others = float(s.iloc[_TOP_N:].sum())
    if others > 0:
        data.append({"name": "Others", "value": others})
    return data


def _scatter_points(df, x, y):
    frame = pd.DataFrame(
        {"x": pd.to_numeric(df[x], errors="coerce"), "y": pd.to_numeric(df[y], errors="coerce")}
    ).dropna()
    if len(frame) > 500:
        frame = frame.sample(500, random_state=0)
    return [[float(a), float(b)] for a, b in zip(frame["x"], frame["y"])]


def _build_chart(df, spec, numeric, cols) -> dict | None:
    """Validate one (untrusted) chart spec and render it, or None."""
    ctype, x, title = spec.get("type"), spec.get("x"), spec.get("title") or ""
    if ctype not in _ALLOWED or x not in cols:
        return None

    if ctype == "scatter":
        y = spec.get("y")
        if x not in numeric or y not in numeric:
            return None
        pts = _scatter_points(df, x, y)
        if not pts:
            return None
        opt = _base_option()
        opt["tooltip"] = {"trigger": "item"}
        opt["legend"] = {"show": False}
        opt["xAxis"] = {"type": "value", "name": x}
        opt["yAxis"] = {"type": "value", "name": y}
        opt["series"] = [{"type": "scatter", "data": pts, "symbolSize": 7}]
        return {"type": "scatter", "title": title, "option": opt}

    series_specs = [s for s in (spec.get("series") or []) if isinstance(s, dict) and s.get("column") in numeric]
    if not series_specs:
        return None

    if ctype == "pie":
        data = _pie_data(df, x, series_specs[0])
        if not data:
            return None
        opt = _base_option()
        opt["tooltip"] = {"trigger": "item", "formatter": "{b}: {c} ({d}%)"}
        opt["legend"] = {"type": "scroll", "bottom": 0}
        opt["series"] = [{"type": "pie", "radius": ["35%", "65%"], "data": data}]
        return {"type": "pie", "title": title, "option": opt}

    cats, series = _categories_and_series(df, x, series_specs, spec.get("x_kind") == "date")
    if not cats:
        return None
    opt = _base_option()
    opt["xAxis"] = {"type": "category", "data": cats}
    opt["yAxis"] = {"type": "value"}
    rendered = []
    for s in series:
        if ctype in _LINE_TYPES:
            d = {"name": s["label"], "type": "line", "smooth": True, "data": s["data"]}
            if ctype == "area":
                d["areaStyle"] = {}
        else:
            d = {"name": s["label"], "type": "bar", "data": s["data"]}
            if ctype == "stacked_bar":
                d["stack"] = "total"
        rendered.append(d)
    if len(rendered) <= 1:
        opt["legend"] = {"show": False}
    opt["series"] = rendered
    return {"type": ctype, "title": title, "option": opt}


def _default_charts(df, entities, column_info, numeric, cols) -> list[dict]:
    """Sensible defaults when the AI gives no charts: a trend line + a category bar."""
    charts = []
    measures = numeric_measure_columns(df, entities, column_info)
    if not measures:
        return charts
    m = measures[0]
    date_col = first_role_column(df, entities, "date")
    if date_col:
        spec = {"type": "line", "title": f"{m} over time", "x": date_col, "x_kind": "date",
                "series": [{"column": m, "aggregation": "sum", "label": m}]}
        c = _build_chart(df, spec, numeric, cols)
        if c:
            charts.append(c)
    cat_col = first_role_column(df, entities, "category")
    if cat_col:
        spec = {"type": "bar", "title": f"{m} by {cat_col}", "x": cat_col, "x_kind": "category",
                "series": [{"column": m, "aggregation": default_aggregation(m), "label": m}]}
        c = _build_chart(df, spec, numeric, cols)
        if c:
            charts.append(c)
    return charts


def run_chart(df: pd.DataFrame, entities: list[dict], column_info: dict, chart_specs=None) -> dict:
    """Build the AI-designed charts (validated), falling back to defaults if none."""
    cols = {str(c) for c in df.columns}
    numeric = set(numeric_columns(column_info))

    charts = []
    for spec in (chart_specs or [])[:_MAX_CHARTS]:
        if isinstance(spec, dict):
            c = _build_chart(df, spec, numeric, cols)
            if c:
                charts.append(c)

    if not charts:
        charts = _default_charts(df, entities, column_info, numeric, cols)
    return {"charts": charts}
