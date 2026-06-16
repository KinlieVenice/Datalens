"""The accuracy gate — never trust the model's column mapping blindly.

Pass 1 can hallucinate a column that doesn't exist. Before any math runs, we
check every mapped column against the real dataframe and drop the ones that
aren't there. This is what prevents a confidently-wrong report (or a KeyError)
later. (Phase 2 adds type-compatibility checks — e.g. a money role must map to
a numeric column; here we only check existence.)
"""

from __future__ import annotations

import pandas as pd


def validate_entities(classification: dict, df: pd.DataFrame) -> dict:
    """Drop any entity whose column isn't actually in the dataframe.

    Returns the classification with a cleaned `entities` list. Mutates a copy,
    not the input.
    """
    real_columns = {str(c) for c in df.columns}
    cleaned = dict(classification)
    cleaned["entities"] = [
        e
        for e in classification.get("entities", [])
        if isinstance(e, dict) and e.get("column") in real_columns
    ]
    return cleaned


def columns_for_role(entities: list[dict], role: str) -> list[str]:
    """Return the column names mapped to a given role (e.g. 'amount', 'date')."""
    return [e["column"] for e in entities if e.get("role") == role and "column" in e]
