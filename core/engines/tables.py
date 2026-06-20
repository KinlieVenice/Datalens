"""Composite tables engine — the AI designs the table *structure*, Python computes
every value.

Supports measure aggregations, derived columns (difference/ratio/share), **counts**
(records per group — for data with no numeric measure), and **cross-tabs**
(`split_by` → one column per another category's values, e.g. Male/Female per job
title). The model emits a structure spec only; Python validates it against the
real dataframe (untrusted) and computes all values. Each table carries a short
`description`. A default count/measure table renders when the AI gives none.
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import AGGREGATIONS, apply_agg, measure_aggregation, numeric_columns
from core.validate_entities import columns_for_role

_DEFAULT_TOP_N = 10
_MAX_TOP_N = 50
_MAX_COLUMNS = 6
_MAX_TABLES = 3
_MAX_SPLIT_COLS = 8


def _norm_agg(value) -> str:
    return value if value in AGGREGATIONS else "sum"


def _usable_dimension(df: pd.DataFrame, col: str) -> bool:
    """A column is a usable grouping dimension unless it's identifier-like."""
    if col not in df.columns:
        return False
    n = len(df)
    distinct = df[col].nunique(dropna=True)
    if distinct == 0 or distinct >= n:
        return False
    return not (n > 20 and distinct / n > 0.9)  # near-unique → an identifier


def _as_percent(kind: str, raw: dict) -> bool:
    if kind == "share":
        return True
    if kind == "ratio":
        return bool(raw.get("as_percent", True))
    return False


def _validate_columns(raw_columns, numeric: set, entities, column_info, notes) -> list[dict]:
    valid = []
    for c in (raw_columns or [])[:_MAX_COLUMNS]:
        if not isinstance(c, dict):
            continue
        kind, label, agg = c.get("kind"), c.get("label") or c.get("kind"), _norm_agg(c.get("aggregation"))
        if kind == "count":
            valid.append({"kind": "count", "label": label or "Count"})
        elif kind == "measure" and c.get("column") in numeric:
            valid.append({"kind": "measure", "label": label, "col": c["column"], "agg": agg})
        elif kind == "difference" and c.get("left_column") in numeric and c.get("right_column") in numeric:
            valid.append({"kind": "difference", "label": label, "left": c["left_column"], "right": c["right_column"], "agg": agg})
        elif kind == "ratio" and c.get("numerator_column") in numeric and c.get("denominator_column") in numeric:
            valid.append({"kind": "ratio", "label": label, "num": c["numerator_column"], "den": c["denominator_column"], "agg": agg, "raw": c})
        elif kind == "share" and c.get("column") in numeric:
            # "% of total" is only meaningful for an ADDITIVE measure. For an
            # averaged/median measure, a share of the total is misleading — drop it.
            if measure_aggregation(c["column"], entities, column_info) == "sum":
                valid.append({"kind": "share", "label": label, "col": c["column"]})
            else:
                notes.append(f"Skipped a “% of total” column for {c['column']} — it isn't an additive measure, so a share of the total isn't meaningful.")
    return valid


def _cross_tab(df, dim, split_by, cross_value, numeric, title, desc) -> dict | None:
    """Rows = `dim`, one column per top `split_by` value, cell = count or measure agg."""
    cv = cross_value if isinstance(cross_value, dict) else {}
    col, agg = cv.get("column"), _norm_agg(cv.get("aggregation"))
    if cv.get("kind") == "measure" and col in numeric:
        pt = df.pivot_table(index=dim, columns=split_by, values=col, aggfunc=("sum" if agg == "sum" else "mean"))
        metric_kind = "measure"
    else:
        pt = pd.crosstab(df[dim], df[split_by])
        metric_kind = "count"
    if pt.empty:
        return None
    keep = list(pt.sum(axis=0).sort_values(ascending=False).head(_MAX_SPLIT_COLS).index)
    pt = pt[keep]
    pt = pt.assign(_t=pt.sum(axis=1)).sort_values("_t", ascending=False).drop(columns="_t").head(_DEFAULT_TOP_N)
    columns_out = [{"label": str(c), "kind": metric_kind, "as_percent": False} for c in pt.columns]
    rows = [
        {"dimension": str(idx), "values": [None if pd.isna(v) else float(v) for v in row.tolist()]}
        for idx, row in pt.iterrows()
    ]
    return {"title": title, "description": desc, "dimension": dim, "columns": columns_out, "rows": rows}


def _build_table(df, spec, numeric, category_cols, entities, column_info, notes) -> dict | None:
    dim = spec.get("dimension")
    if dim not in category_cols or not _usable_dimension(df, dim):
        return None
    title, desc = spec.get("title") or f"By {dim}", spec.get("description") or ""

    split_by = spec.get("split_by")
    if split_by and split_by != dim and split_by in category_cols and _usable_dimension(df, split_by):
        return _cross_tab(df, dim, split_by, spec.get("cross_value"), numeric, title, desc)

    cols = _validate_columns(spec.get("columns"), numeric, entities, column_info, notes)
    if not cols:
        return None

    keys = df[dim]

    def grouped(col, agg):
        s = pd.to_numeric(df[col], errors="coerce").groupby(keys)
        return apply_agg(s, agg)

    series = []
    for c in cols:
        if c["kind"] == "count":
            series.append(df.groupby(keys).size())
        elif c["kind"] == "measure":
            series.append(grouped(c["col"], c["agg"]))
        elif c["kind"] == "difference":
            series.append(grouped(c["left"], c["agg"]) - grouped(c["right"], c["agg"]))
        elif c["kind"] == "ratio":
            num, den = grouped(c["num"], c["agg"]), grouped(c["den"], c["agg"])
            ratio = num / den.replace(0, pd.NA)
            series.append(ratio * 100 if c["raw"].get("as_percent", True) else ratio)
        else:  # share
            s = grouped(c["col"], "sum")
            total = float(s.sum())
            series.append(s / total * 100 if total else s * 0)

    table_df = pd.concat(series, axis=1)
    table_df.columns = [c["label"] for c in cols]

    sort_label = spec.get("sort_by_label")
    if sort_label not in table_df.columns:
        sort_label = table_df.columns[0]
    table_df = table_df.sort_values(sort_label, ascending=False)
    try:
        top_n = int(spec.get("top_n") or _DEFAULT_TOP_N)
    except (TypeError, ValueError):
        top_n = _DEFAULT_TOP_N
    table_df = table_df.head(max(1, min(top_n, _MAX_TOP_N)))

    rows = [
        {"dimension": str(idx), "values": [None if pd.isna(v) else float(v) for v in row.tolist()]}
        for idx, row in table_df.iterrows()
    ]
    columns_out = [
        {"label": c["label"], "kind": c["kind"], "as_percent": _as_percent(c["kind"], c.get("raw", {}))}
        for c in cols
    ]
    return {"title": title, "description": desc, "dimension": dim, "columns": columns_out, "rows": rows}


def _default_tables(df, numeric, category_cols, entities, column_info, notes) -> list[dict]:
    """When the AI gives none: a count (or measure) table per usable category."""
    measures = [c for c in df.columns if c in numeric]
    cats = [c for c in df.columns if c in category_cols and _usable_dimension(df, c)][:2]
    tables = []
    for cat in cats:
        if measures:
            columns = [
                {"kind": "measure", "column": m, "aggregation": measure_aggregation(m, entities, column_info), "label": m}
                for m in measures
            ]
        else:
            columns = [{"kind": "count", "label": "Count"}]
        spec = {"title": f"By {cat}", "description": f"Records grouped by {cat}.", "dimension": cat, "columns": columns}
        built = _build_table(df, spec, numeric, category_cols, entities, column_info, notes)
        if built:
            tables.append(built)
    return tables


def run_tables(df: pd.DataFrame, table_specs, column_info: dict, entities: list[dict]) -> dict:
    """Build the AI-designed tables (validated), falling back to defaults if none."""
    numeric = set(numeric_columns(column_info))
    category_cols = {c for c in columns_for_role(entities, "category") if c in df.columns}
    notes: list[str] = []

    tables = []
    for spec in (table_specs or [])[:_MAX_TABLES]:
        if isinstance(spec, dict):
            built = _build_table(df, spec, numeric, category_cols, entities, column_info, notes)
            if built:
                tables.append(built)

    if not tables:
        tables = _default_tables(df, numeric, category_cols, entities, column_info, notes)
    # De-dupe notes (the same share column can be skipped in several tables).
    return {"tables": tables, "notes": list(dict.fromkeys(notes))}
