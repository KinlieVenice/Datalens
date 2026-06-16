"""Pass 2 — write the story (the LLM's second job).

The model receives only the *computed* results (a tiny summary JSON), never the
raw data, and writes the executive summary, findings, risks, and
recommendations. Grounding (forcing it to use only the numbers we computed) and
a deterministic fallback are Phase 2; here we keep it simple.
"""

from __future__ import annotations

import json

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


def _build_prompt(compact: dict) -> str:
    """Compose the Pass 2 instruction from the computed results."""
    return (
        "You are writing a short executive report from pre-computed analytics.\n"
        "Use ONLY the numbers provided below — do not invent or recompute any "
        "figure. Write a concise summary, key findings, risks, and "
        "recommendations.\n\n"
        f"Computed results: {json.dumps(compact, default=str)}\n"
    )


def narrate(compact: dict) -> dict:
    """Run Pass 2 and return {summary, key_findings, risks, recommendations}."""
    prompt = _build_prompt(compact)
    # Slightly above 0 for more natural prose; still grounded by the prompt.
    return llm.generate_json(
        model=llm.pass2_model(),
        prompt=prompt,
        schema=_NARRATE_SCHEMA,
        temperature=0.3,
    )
