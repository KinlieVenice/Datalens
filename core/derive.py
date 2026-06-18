"""Derived columns — small deterministic enrichments computed before analysis.

Currently: derive `Age` (years) from a birthdate column so demographic files
support "average age by group". The derived column is added to the dataframe and
to column_info (as numeric) so the engines and the AI treat it like any measure.
"""

from __future__ import annotations

import re

import pandas as pd

_BIRTH_NAME = re.compile(r"(birth|dob|born)", re.I)


def derive_columns(df: pd.DataFrame, column_info: dict) -> tuple[pd.DataFrame, dict]:
    """Add derived columns (in place). Returns (df, column_info)."""
    if "Age" in df.columns:
        return df, column_info
    for col, info in list(column_info.items()):
        if info.get("inferred_type") == "date" and _BIRTH_NAME.search(str(col)):
            dob = pd.to_datetime(df[col], errors="coerce")
            age = ((pd.Timestamp.today() - dob).dt.days / 365.25)
            age = age.where(age.between(0, 120))  # drop implausible dates
            if age.notna().mean() >= 0.5:
                df["Age"] = age.round(0)
                column_info["Age"] = {
                    "inferred_type": "numeric", "confidence": 0.9,
                    "parse_failure_ratio": 0.0, "ambiguous": False,
                }
            break
    return df, column_info
