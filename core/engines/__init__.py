"""Compute engines: the Python side that does ALL the math.

Each engine takes the dataframe plus the validated entity mapping and returns
plain JSON-serializable results. The LLM never computes these numbers — that's
the accuracy guarantee. In Phase 1 they run sequentially; parallelism is a
later phase.
"""
