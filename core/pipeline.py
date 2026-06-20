"""Orchestrates the whole pipeline, end to end (Phase 2).

Flow: limits -> parse -> normalize -> structural validate -> Pass 1 (or generic)
-> entity validation -> engines -> Pass 2 (grounded) -> assembled report, with a
two-tier cache so changing the goal only re-runs the cheap narrative.

This function knows nothing about HTTP. The FastAPI layer (and, later, a worker)
just hands it the file bytes and gets back a plain dict.
"""

from __future__ import annotations

from core import cache, classify, derive, generic, limits, narrate
from core.engines import anomaly, chart, kpi, tables, trend
from core.metadata import extract_metadata, load_dataframe
from core.normalize import normalize
from core.validate import check_header, has_category, has_numeric, validate_structure
from core.validate_entities import validate_entities


def _compute(df, column_info, goal: str, description: str) -> tuple[dict, dict]:
    """Run Pass 1 (or the generic fallback) + all engines. Returns (classification, results)."""
    metadata = extract_metadata(df, column_info)

    # Pass 1 is goal-aware, so it runs on every report with numeric columns to
    # tailor the metric per measure + the goal's primary breakdown. The
    # deterministic heuristic stays as the failure fallback (not the default).
    classification = None
    source = "heuristic"
    if has_numeric(column_info) or has_category(column_info):
        try:
            classification = classify.classify_dataset(metadata, goal, description)
            source = "ai"
        except Exception:  # noqa: BLE001 — fall back deterministically
            classification, source = None, "heuristic"
    if classification is None:
        classification = generic.build_generic_classification(column_info)

    classification = validate_entities(classification, df, column_info)
    entities = classification["entities"]

    # AI-designed composite tables (validated); Python computes every value.
    # run_tables also reports why any column was dropped (e.g. a non-additive share).
    tables_out = tables.run_tables(df, classification.get("tables"), column_info, entities)
    results = {
        "kpis": kpi.run_kpi(df, entities, column_info),
        "trend": trend.run_trend(df, entities, column_info),
        "anomalies": anomaly.run_anomaly(df, entities, column_info),
        "tables": tables_out["tables"],
        "table_notes": tables_out.get("notes", []),
        "charts": chart.run_chart(df, entities, column_info, classification.get("charts"))["charts"],
        "classification_source": source,
    }
    return classification, results


def _report_notes(column_info: dict, results: dict) -> list[str]:
    """Plain-language reasons shown at the top when a section can't be built."""
    notes = list(results.get("table_notes", []))
    cats = [c for c, i in column_info.items() if i.get("inferred_type") == "categorical"]
    dates = [c for c, i in column_info.items() if i.get("inferred_type") == "date"]
    if not results["tables"]:
        if not cats:
            notes.append(
                "No breakdown tables: this file has no category column to group by — "
                "every column looks like an identifier, a date, or free text. Add a "
                "column with repeating labels (e.g. region, department, status) to see breakdowns."
            )
        else:
            notes.append("No breakdown tables matched this goal.")
    if not results["charts"]:
        if not cats and not dates:
            notes.append(
                "No charts: there's nothing to plot — no category or date for an axis, "
                "and no measure or count to show."
            )
        else:
            notes.append("No charts matched this goal.")
    return notes


def run(file_bytes: bytes, goal: str = "", description: str = "", publish=None) -> dict:
    """Run a CSV through the full pipeline and return the assembled JSON report.

    `publish(event, data)` is an optional callback used to stream progress (SSE):
    the fast computed sections are emitted first, then the slow AI narrative — so
    the browser shows KPIs/charts before the narrative finishes. For the plain
    synchronous endpoint it defaults to a no-op.
    """
    emit = publish or (lambda event, data: None)

    # 1. Fail-fast limits + parse + normalize (BEFORE validation).
    limits.check_upload_size(file_bytes)
    df = load_dataframe(file_bytes)
    check_header(df)  # reject a file whose first row is data, not headers
    df, column_info = normalize(df)
    df, column_info = derive.derive_columns(df, column_info)  # e.g. Age from a birthdate
    limits.check_dimensions(df)
    validate_structure(df)
    emit("status", {"stage": "computing"})

    # 2. Compute tier (cached on file bytes + goal + description + pipeline version,
    #    because Pass 1 is goal-aware).
    compute_hash = cache.compute_key(file_bytes, goal, description)
    cached = cache.get_compute(compute_hash)
    if cached is not None:
        classification, results = cached
        compute_cached = True
    else:
        classification, results = _compute(df, column_info, goal, description)
        cache.set_compute(compute_hash, (classification, results))
        compute_cached = False

    # Emit the fast, computed pieces immediately (KPIs first).
    emit("meta", {
        "dataset_type": classification.get("dataset_type"),
        "classification_source": results.get("classification_source", "heuristic"),
        "entities": classification["entities"],
        "recommended_kpis": classification.get("recommended_kpis", []),
        "column_types": {c: i.get("inferred_type") for c, i in column_info.items()},
    })
    notes = _report_notes(column_info, results)
    emit("notes", notes)
    emit("kpis", results["kpis"])
    emit("trend", results["trend"])
    emit("anomalies", results["anomalies"])
    emit("tables", results["tables"])
    emit("charts", results["charts"])

    # 3. Narrative tier (cached on compute hash + goal + description) — the slow part.
    compact = {
        "dataset_type": classification.get("dataset_type"),
        "kpis": results["kpis"],
        "trend": results["trend"],
        "anomalies": results["anomalies"],
        "tables": results["tables"],
    }
    narrative_hash = cache.narrative_key(compute_hash, goal, description)
    narrative = cache.get_narrative(narrative_hash)
    narrative_cached = narrative is not None
    if narrative is None:
        emit("status", {"stage": "narrating"})
        narrative = narrate.narrate(compact, goal, description)
        # Don't cache a degraded result (the deterministic fallback template) —
        # otherwise a transient Gemini failure gets served for the whole TTL.
        # Let the next request retry instead.
        if not narrative.get("fallback"):
            cache.set_narrative(narrative_hash, narrative)
    emit("narrative", narrative)

    # 4. Assemble the report.
    report = {
        "dataset_type": classification.get("dataset_type"),
        "classification_source": results.get("classification_source", "heuristic"),
        "entities": classification["entities"],
        "recommended_kpis": classification.get("recommended_kpis", []),
        "column_types": {c: i.get("inferred_type") for c, i in column_info.items()},
        "kpis": results["kpis"],
        "trend": results["trend"],
        "anomalies": results["anomalies"],
        "tables": results["tables"],
        "charts": results["charts"],
        "narrative": narrative,
        "notes": notes,
        "cache": {"compute_hit": compute_cached, "narrative_hit": narrative_cached},
    }
    emit("done", {"cache": report["cache"]})
    return report
