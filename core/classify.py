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
                    # For measure columns: how the value aggregates across rows.
                    # The single source of truth that drives every engine default.
                    "aggregation": {"type": "STRING", "enum": ["sum", "average", "median"]},
                },
                "required": ["role", "column"],
            },
        },
        "recommended_kpis": {"type": "ARRAY", "items": {"type": "STRING"}},
        # The table(s) that best answer the user's goal. The model designs the
        # STRUCTURE only; Python computes every value. Columns are a fixed safe
        # vocabulary — measure / difference / ratio / share.
        "tables": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "description": {"type": "STRING"},
                    "dimension": {"type": "STRING"},
                    # Cross-tab: split the dimension by another category's values
                    # (one column per value), cell = cross_value (default count).
                    "split_by": {"type": "STRING"},
                    "cross_value": {
                        "type": "OBJECT",
                        "properties": {
                            "kind": {"type": "STRING", "enum": ["count", "measure"]},
                            "column": {"type": "STRING"},
                            "aggregation": {"type": "STRING", "enum": ["sum", "average", "median"]},
                        },
                    },
                    "columns": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "kind": {"type": "STRING", "enum": ["count", "measure", "difference", "ratio", "share"]},
                                "label": {"type": "STRING"},
                                "column": {"type": "STRING"},
                                "left_column": {"type": "STRING"},
                                "right_column": {"type": "STRING"},
                                "numerator_column": {"type": "STRING"},
                                "denominator_column": {"type": "STRING"},
                                "aggregation": {"type": "STRING", "enum": ["sum", "average", "median"]},
                                "as_percent": {"type": "BOOLEAN"},
                            },
                            "required": ["kind", "label"],
                        },
                    },
                    "sort_by_label": {"type": "STRING"},
                    "top_n": {"type": "INTEGER"},
                },
                "required": ["title", "dimension", "columns"],
            },
        },
        # The chart(s) that best show the data for the goal. Model picks the TYPE;
        # Python computes + renders. Same safe-spec idea as tables.
        "charts": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "type": {"type": "STRING", "enum": ["line", "area", "bar", "grouped_bar", "stacked_bar", "pie", "scatter"]},
                    "title": {"type": "STRING"},
                    "description": {"type": "STRING"},
                    "x": {"type": "STRING"},
                    "x_kind": {"type": "STRING", "enum": ["date", "category", "numeric"]},
                    # split_by → one series per the split category's values (counts/measure).
                    "split_by": {"type": "STRING"},
                    "series": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "kind": {"type": "STRING", "enum": ["count", "measure"]},
                                "column": {"type": "STRING"},
                                "aggregation": {"type": "STRING", "enum": ["sum", "average", "median"]},
                                "label": {"type": "STRING"},
                            },
                        },
                    },
                    "y": {"type": "STRING"},
                },
                "required": ["type", "title", "x", "x_kind"],
            },
        },
    },
    "required": ["dataset_type", "entities", "recommended_kpis", "tables", "charts"],
}


def _build_prompt(metadata: dict, goal: str, description: str) -> str:
    """Compose the Pass 1 instruction from the dataset metadata + the user's intent."""
    return (
        "You are a data analyst classifying a dataset from ANY domain (business, "
        "health, science, government, sports, demographics, finance, etc.) and "
        "planning the most useful analysis for the user's stated goal.\n\n"
        f"Dataset description (from the user): {description}\n"
        f"Analysis goal (from the user): {goal}\n\n"
        "Given the column names, inferred types, and sample rows, return:\n"
        "- dataset_type: a short label (e.g. 'sales', 'health', 'climate', 'hr').\n"
        "- entities: map columns to roles 'amount' (a numeric measure), 'date', "
        "'category', 'id'. For every measure, set `aggregation` by whether the "
        "quantity is ADDITIVE across rows:\n"
        "    • sum — additive amounts/counts (sales, revenue, units, headcount, "
        "annual CO2 emissions, number of cases).\n"
        "    • average — intensive/normalized values where adding rows is "
        "meaningless (rates, ratios, percentages, prices, ages, life expectancy, "
        "temperatures, scores, indices, per-capita / GDP-per-capita, densities).\n"
        "    • median — like average, but for skewed/outlier-heavy values "
        "(incomes, house prices).\n"
        "  Examples: life expectancy per country-year → average; GDP per capita → "
        "average; annual CO2 emissions → sum; test score → average.\n"
        "  A numeric column that is really a YEAR or time index (e.g. 1990, 2000, "
        "2010) is a time/dimension axis — give it role 'date' or 'category', "
        "NEVER 'amount', and never sum it. Latitude/longitude/zip/postal/"
        "coordinate-like numeric columns are identifiers (role 'id'), not "
        "measures.\n"
        "- recommended_kpis: 3-6 short KPI names.\n"
        "- tables: 1-3 tables that best answer the user's goal. Each has a "
        "`dimension` (category column), a one-sentence `description` (what it shows "
        "+ what to learn), and either `columns` or a cross-tab. Column kinds:\n"
        "    • count: {} — number of records per group (USE THIS when there is no "
        "numeric measure, e.g. demographic data).\n"
        "    • measure: {column, aggregation} — 'sum' for additive amounts, "
        "'average' for rates/percentages/prices/scores, 'median' for skewed "
        "values. Use the same aggregation you set for that column's entity.\n"
        "    • difference / ratio / share — agg(left)−agg(right) / agg(num)/agg(den) "
        "/ group's % of the column total.\n"
        "  To COMPARE one category across another category's values (e.g. 'compare "
        "male vs female'), use a CROSS-TAB: set `split_by` to the comparison "
        "category (Sex) and `cross_value` to {kind:'count'} (or a measure) — this "
        "makes one column per value (Male, Female). Also offer a simple count-by-"
        "<that category> table. To compare two MEASURES, put them as columns in ONE "
        "table with a `difference`/`ratio`. Give columns a `label`; set "
        "`sort_by_label`.\n"
        "- charts: 1-4 charts that best SHOW the data, each with a one-sentence "
        "`description`. Pick the TYPE: `line`/`area` for a measure over a date "
        "(x_kind 'date'); `bar`/`pie` for ONE thing by category — use a count "
        "series ({kind:'count'}) when there's no measure; `grouped_bar`/"
        "`stacked_bar` to COMPARE — either multiple measure `series`, or set "
        "`split_by` to a category to get one series per its values (e.g. x=Job "
        "Title, split_by=Sex, count = Male/Female bars per title); `scatter` for "
        "two numeric columns (x_kind 'numeric', `x` and `y`). `series`/`y` columns "
        "must be numeric (count needs none).\n\n"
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
    """Run Pass 1 and return {dataset_type, entities, recommended_kpis, tables,
    charts}. Each measure entity carries a per-column `aggregation`
    (sum/average/median) — the single source of truth the engines resolve.

    Goal/description make it tailor the aggregation choices and the analysis
    design. Tries the primary model, then a fallback model if it's exhausted/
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
