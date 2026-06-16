"""Pass 2 — write the story, grounded in the computed numbers (Phase 2).

The model receives only the *computed* results, plus an explicit list of the
numeric facts written in Python. It's told to use only those numbers and to mark
any cause as a possibility, not a fact. If the model call fails or returns
unusable output, we emit a deterministic Python-templated summary so the report
still renders — it's just less prose.
"""

from __future__ import annotations

import json
import sys

from core import llm

_NARRATE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING"},
        "key_findings": {"type": "ARRAY", "items": {"type": "STRING"}},
        "risks": {"type": "ARRAY", "items": {"type": "STRING"}},
        "recommendations": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["summary", "key_findings", "risks", "recommendations"],
}


def _facts(compact: dict) -> list[str]:
    """Build the immutable numeric claims (fixed strings) from computed results.

    These are the only numbers the model is allowed to use, and they double as
    the deterministic fallback.
    """
    kpis = compact.get("kpis", {})
    facts = [f"Total records: {kpis.get('total_records', 0):,}."]
    for col, m in kpis.get("measures", {}).items():
        facts.append(
            f"{col}: total {m['sum']:,.2f}, average {m['mean']:,.2f}, "
            f"median {m.get('median', m['mean']):,.2f}, min {m['min']:,.2f}, "
            f"max {m['max']:,.2f} (n={m['count']})."
        )
    for col, rng in kpis.get("date_ranges", {}).items():
        facts.append(f"{col} ranges from {rng['min']} to {rng['max']}.")
    for col, cat in kpis.get("categories", {}).items():
        facts.append(f"{col}: {cat['distinct']} distinct values.")

    trend = compact.get("trend", {})
    if trend.get("available") and trend.get("direction") not in (None, "insufficient_data"):
        facts.append(
            f"Trend of {trend.get('measure_column')} over {trend.get('date_column')}: "
            f"{trend['direction']}"
            + (" (statistically significant)." if trend.get("significant") else ".")
        )

    growth = trend.get("growth", {}) if isinstance(trend, dict) else {}
    if growth.get("available") and growth.get("growth_rate") is not None:
        facts.append(
            f"{trend.get('measure_column')} changed {growth['growth_rate'] * 100:+.1f}% "
            f"from {growth['first_period']['period']} to {growth['last_period']['period']}."
        )

    # One segmentation/Pareto headline (the primary category × measure) — kept
    # bounded so the facts list doesn't explode.
    for cat_col, measures_map in compact.get("segments", {}).get("by_category", {}).items():
        for measure_col, seg in measures_map.items():
            if seg["breakdown"]:
                top = seg["breakdown"][0]
                facts.append(
                    f"Top {cat_col} by {measure_col}: {top['value']} "
                    f"({top['share'] * 100:.0f}% of total); "
                    f"top 3 = {seg['pareto']['top3_share'] * 100:.0f}%."
                )
            break
        break

    flagged = compact.get("anomalies", {}).get("flagged", [])
    if flagged:
        cols = ", ".join(f["column"] for f in flagged)
        facts.append(f"Outliers detected in: {cols}.")
    return facts


def _deterministic(compact: dict, facts: list[str], reason: str = "") -> dict:
    """Python-templated report used when the LLM call can't be trusted.

    `reason` records WHY we fell back (model error, bad shape) so it's debuggable
    instead of silently swallowed.
    """
    if reason:
        print(f"[narrate] Pass 2 fell back to deterministic summary: {reason}", file=sys.stderr)
    return {
        "summary": " ".join(facts) if facts else "No computable metrics were found.",
        "key_findings": facts,
        "risks": [],
        "recommendations": [],
        "fallback": True,
        "fallback_reason": reason,
    }


def _build_prompt(compact: dict, facts: list[str], goal: str, description: str) -> str:
    """Compose the grounded Pass 2 instruction."""
    context = ""
    if description:
        context += f"Dataset description from the user: {description}\n"
    if goal:
        context += f"The user's analysis goal: {goal}\n"
    return (
        "You are writing a short executive report from pre-computed analytics.\n"
        "Use ONLY the numeric facts listed below — do not invent, recompute, or "
        "round differently. If you suggest a CAUSE for something, phrase it as a "
        "possible explanation ('this may indicate...'), never as a fact.\n\n"
        f"{context}\n"
        f"Numeric facts (the only numbers you may cite):\n- " + "\n- ".join(facts) + "\n\n"
        f"Full computed results: {json.dumps(compact, default=str)}\n"
    )


def narrate(compact: dict, goal: str = "", description: str = "") -> dict:
    """Run Pass 2; fall back to a deterministic summary if the model fails."""
    facts = _facts(compact)
    prompt = _build_prompt(compact, facts, goal, description)

    # Try the preferred model (with the client's built-in backoff/retry on 503),
    # then a fallback model if it stays overloaded, then the deterministic
    # template as a last resort. Dedupe in case both env vars are the same.
    models = list(dict.fromkeys([llm.pass2_model(), llm.pass2_fallback_model()]))
    last_reason = ""
    for i, model in enumerate(models):
        try:
            result = llm.generate_json(
                model=model, prompt=prompt, schema=_NARRATE_SCHEMA, temperature=0.3
            )
            if not isinstance(result, dict) or "summary" not in result:
                last_reason = f"{model}: model returned unexpected shape"
                continue
            result["fallback"] = False
            if i > 0:  # served by the fallback model, not the preferred one
                result["narrated_by"] = model
            return result
        except Exception as exc:  # noqa: BLE001 — try next model, then template
            last_reason = f"{model}: {type(exc).__name__}: {exc}"
    return _deterministic(compact, facts, last_reason)
