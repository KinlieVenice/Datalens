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
    },
    "required": ["dataset_type", "entities", "recommended_kpis"],
}


def _build_prompt(metadata: dict) -> str:
    """Compose the Pass 1 instruction from the dataset metadata."""
    return (
        "You are a data analyst classifying a business spreadsheet.\n"
        "Given the column names, their inferred types, and a few sample rows, "
        "return:\n"
        "- dataset_type: a short label (e.g. 'sales', 'inventory', 'hr', "
        "'generic').\n"
        "- entities: map columns to business roles. Use roles: 'amount' "
        "(money/measure to aggregate), 'date', 'category', 'id'.\n"
        "- recommended_kpis: 3-6 short KPI names worth computing.\n\n"
        "RULES:\n"
        "- Respect the inferred types below. A column inferred as 'id' is an "
        "identifier or code (e.g. customer_code, so_number) — map it to 'id', "
        "NEVER to 'amount'/'measure'. A column inferred as 'date' is a date — "
        "map it to 'date', never 'amount'.\n"
        "- Identifiers, codes, phone/order numbers, and dates must never be "
        "treated as money to sum, even if they look numeric.\n"
        "- Only include columns that exist in the list below.\n\n"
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


def classify_dataset(metadata: dict) -> dict:
    """Run Pass 1 and return {dataset_type, entities, recommended_kpis}.

    temperature=0 so identical files classify identically (reproducibility).
    """
    prompt = _build_prompt(metadata)
    return llm.generate_json(
        model=llm.pass1_model(),
        prompt=prompt,
        schema=_CLASSIFY_SCHEMA,
        temperature=0.0,
    )
