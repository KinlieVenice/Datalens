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
    """Lazily create and cache the Gemini client (needs GEMINI_API_KEY)."""
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env and add "
                "your key from https://aistudio.google.com/apikey"
            )
        _client = genai.Client(api_key=api_key)
    return _client


def pass1_model() -> str:
    """Model ID for Pass 1 (classification)."""
    return os.environ.get("GEMINI_MODEL_PASS1", "gemini-3.1-flash-lite")


def pass2_model() -> str:
    """Model ID for Pass 2 (narrative). Stable free-tier model by default."""
    return os.environ.get("GEMINI_MODEL_PASS2", "gemini-2.5-flash")


def generate_json(*, model: str, prompt: str, schema: dict, temperature: float = 0.0) -> dict:
    """Send `prompt` to the LLM and return parsed JSON matching `schema`.

    Uses Gemini's structured-output mode (response_mime_type + response_schema)
    so the result is guaranteed-valid JSON we can parse without prompt-and-pray.
    `schema` is a Gemini schema dict (uppercase types: OBJECT/ARRAY/STRING...).
    """
    client = _get_client()
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            temperature=temperature,
        ),
    )
    return json.loads(response.text)
