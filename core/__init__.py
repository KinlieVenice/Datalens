"""DataLens core: framework-agnostic pipeline functions.

Nothing in this package may import FastAPI, queues, or Redis. The only
exception is `core/llm.py`, which talks to the Gemini SDK behind a generic
interface. In Phase 1 a single FastAPI process calls these functions directly;
in a later phase a worker calls the exact same functions. Keeping that
discipline is what makes the eventual API/worker split "change the caller,"
not "rewrite the logic."
"""
