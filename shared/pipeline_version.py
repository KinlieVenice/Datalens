"""Pipeline version stamp.

This string is folded into the compute-cache key. Bump it whenever a change to
normalization, classification prompts, or any engine would change the computed
results — that invalidates stale cached results instead of silently serving
inconsistent ones.
"""

PIPELINE_VERSION = "6"  # bumped: count-based tables/charts, cross-tabs, descriptions, notes
