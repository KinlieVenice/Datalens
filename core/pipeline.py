"""Orchestrates the whole pipeline, end to end (Phase 2).

Flow: limits -> parse -> normalize -> structural validate -> Pass 1 (or generic)
-> entity validation -> engines -> Pass 2 (grounded) -> assembled report, with a
two-tier cache so changing the goal only re-runs the cheap narrative.

This function knows nothing about HTTP. The FastAPI layer (and, later, a worker)
just hands it the file bytes and gets back a plain dict.
"""

from __future__ import annotations

from core import cache, classify, generic, limits, narrate
from core.engines import anomaly, chart, kpi, segment, trend
from core.metadata import extract_metadata, load_dataframe
from core.normalize import normalize
from core.validate import check_header, has_numeric, validate_structure
from core.validate_entities import validate_entities


def _compute(df, column_info) -> tuple[dict, dict]:
    """Run Pass 1 (or the generic fallback) + all engines. Returns (classification, results)."""
    metadata = extract_metadata(df, column_info)

    # Heuristic-first (§8.4): only spend an AI call when a column is genuinely
    # ambiguous. A confident, standard file is classified deterministically with
    # no AI call. On any classification failure, fall back to the generic mapping.
    classification = None
    source = "heuristic"
    if has_numeric(column_info) and classify.needs_classification(column_info):
        try:
            classification = classify.classify_dataset(metadata)
            source = "ai"
        except Exception:  # noqa: BLE001 — fall back deterministically (Phase 6 adds retry/breaker)
            classification, source = None, "heuristic"
    if classification is None:
        classification = generic.build_generic_classification(column_info)

    classification = validate_entities(classification, df, column_info)
    entities = classification["entities"]

    results = {
        "kpis": kpi.run_kpi(df, entities, column_info),
        "trend": trend.run_trend(df, entities, column_info),
        "anomalies": anomaly.run_anomaly(df, entities, column_info),
        "segments": segment.run_segment(df, entities, column_info),
        "charts": chart.run_chart(df, entities, column_info)["charts"],
        "classification_source": source,
    }
    return classification, results


def run(file_bytes: bytes, goal: str = "", description: str = "") -> dict:
    """Run a CSV through the full pipeline and return the assembled JSON report."""
    # 1. Fail-fast limits + parse + normalize (BEFORE validation).
    limits.check_upload_size(file_bytes)
    df = load_dataframe(file_bytes)
    check_header(df)  # reject a file whose first row is data, not headers
    df, column_info = normalize(df)
    limits.check_dimensions(df)
    validate_structure(df)

    # 2. Compute tier (cached on file bytes + pipeline version).
    compute_hash = cache.compute_key(file_bytes)
    cached = cache.get_compute(compute_hash)
    if cached is not None:
        classification, results = cached
        compute_cached = True
    else:
        classification, results = _compute(df, column_info)
        cache.set_compute(compute_hash, (classification, results))
        compute_cached = False

    # 3. Narrative tier (cached on compute hash + goal + description).
    compact = {
        "dataset_type": classification.get("dataset_type"),
        "kpis": results["kpis"],
        "trend": results["trend"],
        "anomalies": results["anomalies"],
        "segments": results["segments"],
    }
    narrative_hash = cache.narrative_key(compute_hash, goal, description)
    narrative = cache.get_narrative(narrative_hash)
    narrative_cached = narrative is not None
    if narrative is None:
        narrative = narrate.narrate(compact, goal, description)
        cache.set_narrative(narrative_hash, narrative)

    # 4. Assemble the report.
    return {
        "dataset_type": classification.get("dataset_type"),
        "classification_source": results.get("classification_source", "heuristic"),
        "entities": classification["entities"],
        "recommended_kpis": classification.get("recommended_kpis", []),
        "column_types": {c: i.get("inferred_type") for c, i in column_info.items()},
        "kpis": results["kpis"],
        "trend": results["trend"],
        "anomalies": results["anomalies"],
        "segments": results["segments"],
        "charts": results["charts"],
        "narrative": narrative,
        "cache": {"compute_hit": compute_cached, "narrative_hit": narrative_cached},
    }
