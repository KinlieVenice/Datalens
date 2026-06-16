"""Read an uploaded CSV into a dataframe and extract the lightweight metadata
the LLM needs for Pass 1.

The LLM only ever sees this small payload (column names, types, a few sample
rows) — never the full dataset. That's the cost and privacy lever.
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

    Raises ValidationError if the bytes aren't a readable, non-empty CSV.
    (Messy-type normalization — currency symbols, comma decimals, dates — is
    Phase 2; here we just need a clean parse.)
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


def extract_metadata(df: pd.DataFrame, sample_size: int = 5) -> dict:
    """Build the compact metadata payload sent to the LLM for classification.

    Returns column names, their inferred pandas dtypes, the row count, and a
    handful of sample rows — never the whole dataset.
    """
    sample = df.head(sample_size).where(pd.notna(df.head(sample_size)), None)
    return {
        "columns": [str(c) for c in df.columns],
        "dtypes": {str(c): str(t) for c, t in df.dtypes.items()},
        "row_count": int(len(df)),
        "sample_rows": sample.to_dict(orient="records"),
    }
