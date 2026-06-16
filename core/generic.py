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

    Includes heuristic `measure_aggregations` so dynamic breakdowns still work
    without the AI; `primary_breakdown` is None (no goal interpretation here).
    """
    entities = []
    measure_aggregations = []
    for col, info in column_info.items():
        kind = info.get("inferred_type")
        if kind == "numeric":
            entities.append({"role": "amount", "column": col})
            measure_aggregations.append({"column": col, "aggregation": default_aggregation(col)})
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
        "measure_aggregations": measure_aggregations,
        "primary_breakdown": None,
    }
