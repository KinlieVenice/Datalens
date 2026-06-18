"""Hard limits (cost + security) and prompt-injection sanitization.

These are enforced before heavy work runs (fail fast) and before any cell value
is sent to the LLM. They're cheap and they're real attack-surface reduction.
"""

from __future__ import annotations

import pandas as pd

from core.metadata import ValidationError

# Defaults — see DataLens-ARCHITECTURE.md §5.1.
MAX_FILE_BYTES = 100 * 1024 * 1024  # 100 MB — OOM / cost protection
MAX_ROWS = 500_000                 # worker memory + token blowup
MAX_COLUMNS = 100                  # Pass 1 sample-row token blowup
MAX_SEGMENT_CARDINALITY = 50       # don't segment by a category with too many distinct values

# Cells starting with these are treated as formulas by spreadsheet apps — a
# classic CSV-injection / formula-injection vector. We also strip a leading tab.
_DANGEROUS_PREFIXES = ("=", "+", "-", "@")


def check_upload_size(file_bytes: bytes) -> None:
    """Reject an oversized upload before we even parse it."""
    if len(file_bytes) > MAX_FILE_BYTES:
        mb = MAX_FILE_BYTES // (1024 * 1024)
        raise ValidationError(f"File too large — the limit is {mb} MB.")


def check_dimensions(df: pd.DataFrame) -> None:
    """Reject a dataframe with too many rows or columns."""
    if len(df) > MAX_ROWS:
        raise ValidationError(f"Too many rows — the limit is {MAX_ROWS:,}.")
    if len(df.columns) > MAX_COLUMNS:
        raise ValidationError(f"Too many columns — the limit is {MAX_COLUMNS}.")


def sanitize_cell(value):
    """Neutralize formula/prompt injection carried in a single cell or header.

    Strips a leading tab and prefixes a dangerous leading character with a quote
    so it can't be interpreted as a formula. Non-strings pass through unchanged.
    """
    if not isinstance(value, str):
        return value
    stripped = value.lstrip("\t")
    if stripped[:1] in _DANGEROUS_PREFIXES:
        return "'" + stripped
    return value


def sanitize_record(record: dict) -> dict:
    """Sanitize both keys and values of one sample row before it goes to the LLM."""
    return {sanitize_cell(k): sanitize_cell(v) for k, v in record.items()}
