"""Read an uploaded CSV into a dataframe and extract the lightweight metadata
the LLM needs for Pass 1.

The LLM only ever sees this small payload (column names, types, a few sample
rows) — never the full dataset. Sample cells and headers are sanitized first to
neutralize formula/prompt injection. That's the cost and privacy lever.
"""

from __future__ import annotations

import io

import pandas as pd


class ValidationError(Exception):
    """Raised when input can't be parsed or fails the schema gate.

    The API layer turns this into a clean 4xx response with the message,
    instead of a 500 / stack trace.
    """


def load_dataframe(file_bytes: bytes) -> pd.DataFrame:
    """Parse raw CSV bytes into a pandas DataFrame.

    Raises ValidationError if the bytes aren't a readable, non-empty CSV. Type
    normalization (currency, decimals, dates) happens next, in core.normalize.
    """
    if not file_bytes:
        raise ValidationError("The uploaded file is empty.")
    try:
        df = pd.read_csv(io.BytesIO(file_bytes))
    except Exception as exc:  # noqa: BLE001 — surface any parse failure as a clean error
        raise ValidationError(f"Could not read the file as CSV: {exc}") from exc
    if df.empty:
        raise ValidationError("The file has no data rows.")
    return df


def extract_metadata(df: pd.DataFrame, column_info: dict, sample_size: int = 5) -> dict:
    """Build the compact, sanitized metadata payload sent to the LLM.

    Includes the normalized `inferred_type` per column (from core.normalize), so
    Pass 1 classifies against real types, plus a few sanitized sample rows.
    """
    # Import here to avoid a circular import (limits imports ValidationError above).
    from core.limits import sanitize_cell, sanitize_record

    head = df.head(sample_size).where(pd.notna(df.head(sample_size)), None)
    sample_rows = [sanitize_record(r) for r in head.to_dict(orient="records")]

    return {
        "columns": [sanitize_cell(str(c)) for c in df.columns],
        "inferred_types": {str(c): column_info.get(str(c), {}).get("inferred_type") for c in df.columns},
        "row_count": int(len(df)),
        "sample_rows": sample_rows,
    }
