"""Chart engine — the AI designs the charts, Python validates + computes + renders.

Supports measure series, **count** series (frequency — for data with no numeric
measure), and **split_by** (one series per another category's values, e.g. a
Male/Female grouped bar per job title). The model picks the chart TYPE and the
data; Python validates the untrusted spec, computes in pandas, and emits styled
ECharts options. Each chart carries a short `description`. Falls back to sensible
(measure or count) defaults when the AI gives none.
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
_MAX_SPLIT = 8
_MAX_CHARTS = 5
_LINE_TYPES = {"line", "area"}
_BAR_TYPES = {"bar", "grouped_bar", "stacked_bar"}
_ALLOWED = _LINE_TYPES | _BAR_TYPES | {"pie", "scatter"}


def _norm_agg(value) -> str:
    return value if value in ("sum", "average") else "sum"


def _base_option() -> dict:
    return {
        "color": _PALETTE,
        "tooltip": {"trigger": "axis"},
        "legend": {"top": 0},
        "grid": {"left": 48, "right": 24, "top": 36, "bottom": 36, "containLabel": True},
    }


def _series_value(df, keys, spec, numeric):
    """A single series spec → (Series indexed by keys, label), or None if invalid."""
    if (spec or {}).get("kind") == "count":
        return df.groupby(keys).size(), (spec.get("label") or "Count")
    col = (spec or {}).get("column")
    if col not in numeric:
        return None
    g = pd.to_numeric(df[col], errors="coerce").groupby(keys)
    s = g.sum() if _norm_agg(spec.get("aggregation")) == "sum" else g.mean()
    return s, (spec.get("label") or col)


def _categories_and_series(df, x, series_specs, x_is_date, numeric):
    keys = pd.to_datetime(df[x], errors="coerce") if x_is_date else df[x]
    cols = {}
    for spec in series_specs or []:
        if not isinstance(spec, dict):
            continue
        res = _series_value(df, keys, spec, numeric)
        if res is not None:
            cols[res[1]] = res[0]
    if not cols:
        return [], []
    frame = pd.DataFrame(cols).dropna(how="all")
    if frame.empty:
        return [], []
    if x_is_date:
        frame = frame.sort_index()
        cats = [str(i.date()) if hasattr(i, "date") else str(i) for i in frame.index]
    else:
        frame = frame.sort_values(frame.columns[0], ascending=False).head(_TOP_N)
        cats = [str(i) for i in frame.index]
    series = [{"label": c, "data": [None if pd.isna(v) else float(v) for v in frame[c].tolist()]} for c in frame.columns]
    return cats, series


def _split_series(df, x, split_by, metric_spec, x_is_date, numeric):
    """One series per top `split_by` value; value = count (default) or measure."""
    keys = pd.to_datetime(df[x], errors="coerce") if x_is_date else df[x]
    col = (metric_spec or {}).get("column")
    if (metric_spec or {}).get("kind") == "measure" and col in numeric:
        pt = df.assign(_x=keys).pivot_table(
            index="_x", columns=split_by, values=col,
            aggfunc=("sum" if _norm_agg(metric_spec.get("aggregation")) == "sum" else "mean"),
        )
    else:
        pt = pd.crosstab(keys, df[split_by])
    if pt.empty:
        return [], []
    keep = list(pt.sum(axis=0).sort_values(ascending=False).head(_MAX_SPLIT).index)
    pt = pt[keep]
    if x_is_date:
        pt = pt.sort_index()
        cats = [str(i.date()) if hasattr(i, "date") else str(i) for i in pt.index]
    else:
        pt = pt.assign(_t=pt.sum(axis=1)).sort_values("_t", ascending=False).drop(columns="_t").head(_TOP_N)
        cats = [str(i) for i in pt.index]
    series = [{"label": str(c), "data": [None if pd.isna(v) else float(v) for v in pt[c].tolist()]} for c in pt.columns]
    return cats, series


def _pie_data(df, x, spec, numeric):
    if (spec or {}).get("kind") == "count" or not (spec or {}).get("column"):
        s = df.groupby(df[x]).size()
    else:
        col = spec["column"]
        g = pd.to_numeric(df[col], errors="coerce").groupby(df[x])
        s = g.sum() if _norm_agg(spec.get("aggregation")) == "sum" else g.mean()
    s = s.dropna().sort_values(ascending=False)
    if s.empty:
        return []
    data = [{"name": str(i), "value": float(v)} for i, v in s.head(_TOP_N).items()]
    others = float(s.iloc[_TOP_N:].sum())
    if others > 0:
        data.append({"name": "Others", "value": others})
    return data


def _scatter_points(df, x, y):
    frame = pd.DataFrame({"x": pd.to_numeric(df[x], errors="coerce"), "y": pd.to_numeric(df[y], errors="coerce")}).dropna()
    if len(frame) > 500:
        frame = frame.sample(500, random_state=0)
    return [[float(a), float(b)] for a, b in zip(frame["x"], frame["y"])]


def _build_chart(df, spec, numeric, cols) -> dict | None:
    ctype, x = spec.get("type"), spec.get("x")
    title, desc = spec.get("title") or "", spec.get("description") or ""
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
        opt.update({"tooltip": {"trigger": "item"}, "legend": {"show": False},
                    "xAxis": {"type": "value", "name": x}, "yAxis": {"type": "value", "name": y},
                    "series": [{"type": "scatter", "data": pts, "symbolSize": 7}]})
        return {"type": "scatter", "title": title, "description": desc, "option": opt}

    if ctype == "pie":
        data = _pie_data(df, x, (spec.get("series") or [{}])[0], numeric)
        if not data:
            return None
        opt = _base_option()
        opt.update({"tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
                    "legend": {"type": "scroll", "bottom": 0},
                    "series": [{"type": "pie", "radius": ["35%", "65%"], "data": data}]})
        return {"type": "pie", "title": title, "description": desc, "option": opt}

    x_is_date = spec.get("x_kind") == "date"
    split_by = spec.get("split_by")
    if split_by and split_by != x and split_by in cols:
        cats, series = _split_series(df, x, split_by, (spec.get("series") or [{}])[0], x_is_date, numeric)
    else:
        cats, series = _categories_and_series(df, x, spec.get("series"), x_is_date, numeric)
    if not cats or not series:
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
    return {"type": ctype, "title": title, "description": desc, "option": opt}


def _default_charts(df, entities, column_info, numeric, cols) -> list[dict]:
    charts = []
    measures = numeric_measure_columns(df, entities, column_info)
    date_col = first_role_column(df, entities, "date")
    cat_col = first_role_column(df, entities, "category")
    if measures:
        m = measures[0]
        if date_col:
            charts_spec = {"type": "line", "title": f"{m} over time", "description": f"How {m} changes over time.",
                           "x": date_col, "x_kind": "date", "series": [{"column": m, "aggregation": "sum", "label": m}]}
            c = _build_chart(df, charts_spec, numeric, cols)
            if c:
                charts.append(c)
        if cat_col:
            charts_spec = {"type": "bar", "title": f"{m} by {cat_col}", "description": f"{m} for each {cat_col}.",
                           "x": cat_col, "x_kind": "category", "series": [{"column": m, "aggregation": default_aggregation(m), "label": m}]}
            c = _build_chart(df, charts_spec, numeric, cols)
            if c:
                charts.append(c)
    elif cat_col:  # no measures → count chart
        charts_spec = {"type": "bar", "title": f"Count by {cat_col}", "description": f"Number of records in each {cat_col}.",
                       "x": cat_col, "x_kind": "category", "series": [{"kind": "count", "label": "Count"}]}
        c = _build_chart(df, charts_spec, numeric, cols)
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
