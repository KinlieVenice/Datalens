"""FastAPI application layer — the thin HTTP wrapper around core.pipeline.

This package is allowed to import FastAPI; core/ is not. Keeping the web glue
here (and the logic in core/) is what makes the future API/worker split cheap.
"""
