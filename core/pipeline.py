"""Orchestrates the whole Phase 1 pipeline, end to end.

Flow: parse -> validate -> Pass 1 (classify) -> entity validation ->
engines (sequential) -> Pass 2 (narrate) -> assembled report.

This function knows nothing about HTTP. The FastAPI layer (and, later, a
worker) just hands it the file bytes and gets back a plain dict.
"""

from __future__ import annotations

from core import classify, narrate
from core.engines import anomaly, chart, kpi, trend
from core.metadata import extract_metadata, load_dataframe
from core.validate import validate_schema
from core.validate_entities import validate_entities


def run(file_bytes: bytes) -> dict:
    """Run a CSV through the full pipeline and return the assembled JSON report."""
    # 1. Parse + fail-fast validation (raises ValidationError on bad input).
    df = load_dataframe(file_bytes)
    validate_schema(df)

    # 2. Pass 1 — the LLM maps columns to business roles (sees only metadata).
    metadata = extract_metadata(df)
    classification = classify.classify_dataset(metadata)

    # 3. Accuracy gate — drop any column the model invented.
    classification = validate_entities(classification, df)
    entities = classification["entities"]

    # 4. Engines — Python does all the math (sequential in Phase 1).
    kpis = kpi.run_kpi(df, entities)
    trends = trend.run_trend(df, entities)
    anomalies = anomaly.run_anomaly(df, entities)
    charts = chart.run_chart(df, entities)

    # 5. Pass 2 — the LLM writes the narrative from a compact results summary.
    compact = {
        "dataset_type": classification.get("dataset_type"),
        "kpis": kpis,
        "trend": trends,
        "anomalies": anomalies,
    }
    narrative = narrate.narrate(compact)

    # 6. Assemble the full report.
    return {
        "dataset_type": classification.get("dataset_type"),
        "entities": entities,
        "recommended_kpis": classification.get("recommended_kpis", []),
        "kpis": kpis,
        "trend": trends,
        "anomalies": anomalies,
        "charts": charts["charts"],
        "narrative": narrative,
    }
