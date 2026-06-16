"""Pass 1 — understand the data (the LLM's first job).

Given the lightweight metadata (column names + types + a few sample rows), the
model decides what kind of dataset this is and which columns play which
business role (the money column, the date column, an ID, etc.). It returns
*structured JSON*, validated by Gemini's schema mode.

It never sees the full dataset, and it never computes a number — it only maps
meaning. The actual math happens later, in the engines.
"""

from __future__ import annotations

import json

from core import llm

# Gemini schema dict (uppercase types). A flat shape — a list of {role, column}
# pairs rather than a free-form object — keeps the schema simple and robust.
_CLASSIFY_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "dataset_type": {"type": "STRING"},
        "entities": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "role": {"type": "STRING"},
                    "column": {"type": "STRING"},
                },
                "required": ["role", "column"],
            },
        },
        "recommended_kpis": {"type": "ARRAY", "items": {"type": "STRING"}},
        # Per measure: the metric that's meaningful for that column.
        "measure_aggregations": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "column": {"type": "STRING"},
                    "aggregation": {"type": "STRING", "enum": ["sum", "average"]},
                },
                "required": ["column", "aggregation"],
            },
        },
        # The single breakdown that best answers the user's goal (lead with it).
        "primary_breakdown": {
            "type": "OBJECT",
            "properties": {
                "dimension": {"type": "STRING"},
                "measure": {"type": "STRING"},
            },
        },
    },
    "required": ["dataset_type", "entities", "recommended_kpis", "measure_aggregations"],
}


def _build_prompt(metadata: dict, goal: str, description: str) -> str:
    """Compose the Pass 1 instruction from the dataset metadata + the user's intent."""
    return (
        "You are a data analyst classifying a business spreadsheet and planning "
        "the most useful analysis for the user's stated goal.\n\n"
        f"Dataset description (from the user): {description}\n"
        f"Analysis goal (from the user): {goal}\n\n"
        "Given the column names, inferred types, and sample rows, return:\n"
        "- dataset_type: a short label (e.g. 'sales', 'inventory', 'hr').\n"
        "- entities: map columns to roles 'amount' (money/measure), 'date', "
        "'category', 'id'.\n"
        "- recommended_kpis: 3-6 short KPI names.\n"
        "- measure_aggregations: for EACH measure column, the metric that makes "
        "sense — 'sum' for additive amounts/quantities, 'average' for rates, "
        "percentages, prices, ratios, or scores (summing those is meaningless).\n"
        "- primary_breakdown: the ONE {dimension (a category column), measure} "
        "pair that best answers the user's goal — this is shown first.\n\n"
        "RULES:\n"
        "- Respect the inferred types. A column inferred as 'id' is an identifier/"
        "code (e.g. customer_code) — role 'id', NEVER 'amount'. A 'date' column is "
        "a date, never 'amount'. Never sum identifiers, codes, or dates.\n"
        "- Only reference columns that exist in the list below.\n\n"
        f"Columns and inferred types: {json.dumps(metadata['inferred_types'])}\n"
        f"Row count: {metadata['row_count']}\n"
        f"Sample rows: {json.dumps(metadata['sample_rows'], default=str)}\n"
    )


def needs_classification(column_info: dict) -> bool:
    """Should we spend an AI call on this file? (Heuristic-first escalation, §8.4.)

    Only when at least one column is genuinely ambiguous (the heuristic can't tell
    a measure from an identifier). A standard, clearly-typed file is handled
    deterministically with no AI call — the main free-tier cost saving.
    """
    return any(info.get("ambiguous") for info in column_info.values())


def classify_dataset(metadata: dict, goal: str = "", description: str = "") -> dict:
    """Run Pass 1 and return {dataset_type, entities, recommended_kpis,
    measure_aggregations, primary_breakdown}.

    Goal/description make it tailor the aggregation choices and the primary
    breakdown. Tries the primary model, then a fallback model if it's exhausted/
    overloaded (per-model free-tier quotas mean a different model may still have
    capacity). Raises if all models fail — the pipeline then falls back to the
    deterministic heuristic classification (the free floor). temperature=0 for
    reproducibility.
    """
    prompt = _build_prompt(metadata, goal, description)
    models = list(dict.fromkeys([llm.pass1_model(), llm.pass1_fallback_model()]))
    last_exc = None
    for model in models:
        try:
            return llm.generate_json(
                model=model, prompt=prompt, schema=_CLASSIFY_SCHEMA, temperature=0.0
            )
        except Exception as exc:  # noqa: BLE001 — try next model, else re-raise
            last_exc = exc
    raise last_exc
