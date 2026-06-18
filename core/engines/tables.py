"""Composite tables engine — the AI designs the table *structure*, Python computes
every value.

Pass 1 returns table specs (a dimension + a list of columns). Columns come from a
fixed, safe vocabulary — measure / difference / ratio / share — so the model never
emits free-form math; Python does all arithmetic. Specs are treated as untrusted:
every referenced column is validated against the real dataframe before compute,
and anything invalid is dropped. If nothing valid remains, a default table renders.

Example: goal "compare SO vs DR per customer" → one table with columns
[SO Amount (sum), DR Amount (sum), Diff (SO−DR), DR/SO %].
"""

from __future__ import annotations

import pandas as pd

from core.engines._util import default_aggregation, numeric_columns
from core.limits import MAX_SEGMENT_CARDINALITY
from core.validate_entities import columns_for_role

_DEFAULT_TOP_N = 10
_MAX_TOP_N = 50
_MAX_COLUMNS = 6
_MAX_TABLES = 3


def _norm_agg(value) -> str:
    return value if value in ("sum", "average") else "sum"


def _as_percent(col: dict) -> bool:
    """Whether a computed column should display as a percentage."""
    if col["kind"] == "share":
        return True
    if col["kind"] == "ratio":
        return bool(col.get("as_percent", True))
    return False


def _validate_columns(raw_columns: list, numeric: set) -> list[dict]:
    """Keep only well-formed columns whose referenced measures exist and are numeric."""
    valid = []
    for c in (raw_columns or [])[:_MAX_COLUMNS]:
        if not isinstance(c, dict):
            continue
        kind, label, agg = c.get("kind"), c.get("label") or c.get("kind"), _norm_agg(c.get("aggregation"))
        if kind == "measure" and c.get("column") in numeric:
            valid.append({"kind": "measure", "label": label, "col": c["column"], "agg": agg})
        elif kind == "difference" and c.get("left_column") in numeric and c.get("right_column") in numeric:
            valid.append({"kind": "difference", "label": label, "left": c["left_column"], "right": c["right_column"], "agg": agg})
        elif kind == "ratio" and c.get("numerator_column") in numeric and c.get("denominator_column") in numeric:
            valid.append({"kind": "ratio", "label": label, "num": c["numerator_column"], "den": c["denominator_column"], "agg": agg, "as_percent": bool(c.get("as_percent", True))})
        elif kind == "share" and c.get("column") in numeric:
            valid.append({"kind": "share", "label": label, "col": c["column"]})
    return valid


def _build_table(df: pd.DataFrame, spec: dict, numeric: set, category_cols: set) -> dict | None:
    """Compute one table from a (validated) spec, or None if it can't be built."""
    dim = spec.get("dimension")
    if dim not in category_cols:
        return None
    distinct = df[dim].nunique(dropna=True)
    if distinct == 0 or distinct > MAX_SEGMENT_CARDINALITY or distinct >= len(df):
        return None

    cols = _validate_columns(spec.get("columns"), numeric)
    if not cols:
        return None

    keys = df[dim]

    def grouped(col: str, agg: str) -> pd.Series:
        s = pd.to_numeric(df[col], errors="coerce").groupby(keys)
        return s.sum() if agg == "sum" else s.mean()

    series = []
    for c in cols:
        if c["kind"] == "measure":
            series.append(grouped(c["col"], c["agg"]))
        elif c["kind"] == "difference":
            series.append(grouped(c["left"], c["agg"]) - grouped(c["right"], c["agg"]))
        elif c["kind"] == "ratio":
            num, den = grouped(c["num"], c["agg"]), grouped(c["den"], c["agg"])
            ratio = num / den.replace(0, pd.NA)
            series.append(ratio * 100 if c["as_percent"] else ratio)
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
    columns_out = [{"label": c["label"], "kind": c["kind"], "as_percent": _as_percent(c)} for c in cols]
    return {"title": spec.get("title") or f"By {dim}", "dimension": dim, "columns": columns_out, "rows": rows}


def _default_tables(df: pd.DataFrame, numeric: set, category_cols: set) -> list[dict]:
    """AI-free default: per top category, one table with every numeric measure."""
    measures = [c for c in df.columns if c in numeric]
    cats = [
        c for c in df.columns
        if c in category_cols and 0 < df[c].nunique(dropna=True) <= MAX_SEGMENT_CARDINALITY and df[c].nunique(dropna=True) < len(df)
    ][:2]
    tables = []
    for cat in cats:
        spec = {
            "title": f"By {cat}",
            "dimension": cat,
            "columns": [{"kind": "measure", "column": m, "aggregation": default_aggregation(m), "label": m} for m in measures],
        }
        built = _build_table(df, spec, numeric, category_cols)
        if built:
            tables.append(built)
    return tables


def run_tables(df: pd.DataFrame, table_specs, column_info: dict, entities: list[dict]) -> dict:
    """Build the AI-designed tables (validated), falling back to defaults if none."""
    numeric = set(numeric_columns(column_info))
    category_cols = {c for c in columns_for_role(entities, "category") if c in df.columns}

    tables = []
    for spec in (table_specs or [])[:_MAX_TABLES]:
        if isinstance(spec, dict):
            built = _build_table(df, spec, numeric, category_cols)
            if built:
                tables.append(built)

    if not tables:
        tables = _default_tables(df, numeric, category_cols)
    return {"tables": tables}
