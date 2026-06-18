"""The single provider boundary for DataLens.

This is the ONLY module allowed to import the Gemini SDK. Everything else in
`core/` calls `generate_json(...)` and stays provider-agnostic — so swapping
Gemini for another provider (or back to Claude) is a change to this one file,
not a rewrite of the pipeline.

Models are read from the environment so they're swappable without code edits:
  GEMINI_MODEL_PASS1 — cheap structured classification (default flash-lite)
  GEMINI_MODEL_PASS2 — the human-read narrative (default a stronger flash)
"""

from __future__ import annotations

import json
import os

from google import genai
from google.genai import types

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    """Lazily create and cache the Gemini client (needs GEMINI_API_KEY).

    Configured with a request timeout (so a hung call can't block forever) and
    automatic **retry with exponential backoff + jitter** on transient errors
    (408 / 429 / 5xx — including the 503 "high demand" overload). This is the
    right response to a 503: wait briefly and retry, not fail.
    """
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env and add "
                "your key from https://aistudio.google.com/apikey"
            )
        _client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=60_000,  # milliseconds — ceiling for a single request
                retry_options=types.HttpRetryOptions(
                    attempts=4,             # original + 3 retries
                    initial_delay=1.0,      # seconds; grows 1 → 2 → 4 (capped)
                    max_delay=10.0,
                    exp_base=2.0,
                    jitter=1.0,
                    http_status_codes=[408, 429, 500, 502, 503, 504],
                ),
            ),
        )
    return _client


def pass1_model() -> str:
    """Model ID for Pass 1 (classification)."""
    return os.environ.get("GEMINI_MODEL_PASS1", "gemini-3.1-flash-lite")


def pass1_fallback_model() -> str:
    """Secondary Pass 1 model — tried if the primary is exhausted/overloaded.

    Free-tier quotas are PER-MODEL, so a different model often still has capacity
    when the primary hits a 429/503.
    """
    return os.environ.get("GEMINI_MODEL_PASS1_FALLBACK", "gemini-2.5-flash")


def pass2_model() -> str:
    """Model ID for Pass 2 (narrative). Stable free-tier model by default."""
    return os.environ.get("GEMINI_MODEL_PASS2", "gemini-2.5-flash")


def pass2_fallback_model() -> str:
    """Secondary Pass 2 model — tried if the preferred one stays overloaded (503)."""
    return os.environ.get("GEMINI_MODEL_PASS2_FALLBACK", "gemini-3.1-flash-lite")


def generate_json(
    *,
    model: str,
    prompt: str,
    schema: dict,
    temperature: float = 0.0,
    max_output_tokens: int | None = None,
    thinking_budget: int | None = None,
) -> dict:
    """Send `prompt` to the LLM and return parsed JSON matching `schema`.

    Uses Gemini's structured-output mode (response_mime_type + response_schema)
    so the result is guaranteed-valid JSON we can parse without prompt-and-pray.
    `schema` is a Gemini schema dict (uppercase types: OBJECT/ARRAY/STRING...).
    `max_output_tokens` raises the output ceiling for longer prose (Pass 2).
    `thinking_budget=0` disables the model's internal thinking, so the whole
    output budget goes to the visible response (matters for long Pass 2 prose,
    since 2.5-flash spends output tokens thinking by default).
    """
    client = _get_client()
    config_kwargs = {
        "response_mime_type": "application/json",
        "response_schema": schema,
        "temperature": temperature,
    }
    if max_output_tokens is not None:
        config_kwargs["max_output_tokens"] = max_output_tokens
    if thinking_budget is not None:
        config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=thinking_budget)
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(**config_kwargs),
    )
    return json.loads(response.text)
