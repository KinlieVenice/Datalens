"""The `generic` classification — the floor on product quality.

Used when Pass 1 is unparseable/unavailable, or when there are no numeric
columns to anchor a domain-specific analysis. It derives a sensible entity
mapping straight from the inferred column types, so a report still renders
without the LLM: numeric → measure, date → date, id → id, categorical →
category.
"""

from __future__ import annotations

from core.engines._util import default_aggregation


def build_generic_classification(column_info: dict) -> dict:
    """Build a classification dict from column types (the AI-free fallback).

    Leaves `tables` empty — the tables engine then renders default per-category
    tables (each numeric measure as a column). Derived columns need the AI's
    intent, so the heuristic path doesn't produce them.
    """
    entities = []
    for col, info in column_info.items():
        kind = info.get("inferred_type")
        if kind == "numeric":
            # Self-describing aggregation so the no-LLM path also avoids bad sums
            # (e.g. averaging an "age"/"rate" column instead of summing it).
            entities.append({"role": "amount", "column": col, "aggregation": default_aggregation(col)})
        elif kind == "date":
            entities.append({"role": "date", "column": col})
        elif kind == "id":
            entities.append({"role": "id", "column": col})
        elif kind == "categorical":
            entities.append({"role": "category", "column": col})

    return {
        "dataset_type": "generic",
        "entities": entities,
        "recommended_kpis": [
            "Record count",
            "Totals and averages per numeric column",
            "Distinct values per category",
            "Date range",
        ],
        "tables": [],
        "charts": [],
    }
