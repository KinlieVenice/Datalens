"""Two-tier cache (in-process dict for Phase 2; moves to Redis later).

Split by what depends on what, so changing the analysis goal doesn't re-run the
whole expensive pipeline:

  compute_key   = sha256(file_bytes + pipeline_version)   # Pass 1 + all engines
  narrative_key = sha256(compute_hash + goal + description)  # Pass 2 only

`pipeline_version` is in the compute key so a logic/prompt change invalidates
stale results. (Per-user/org scoping and encryption come with auth in Phase 7;
here the dict is global and process-local.)
"""

from __future__ import annotations

import hashlib

from shared.pipeline_version import PIPELINE_VERSION

_compute_cache: dict[str, object] = {}
_narrative_cache: dict[str, object] = {}


def compute_key(file_bytes: bytes) -> str:
    """Key for the expensive, file-only work (Pass 1 + engines)."""
    h = hashlib.sha256()
    h.update(file_bytes)
    h.update(PIPELINE_VERSION.encode())
    return h.hexdigest()


def narrative_key(compute_hash: str, goal: str, description: str) -> str:
    """Key for the cheap, goal-dependent narrative (Pass 2 only)."""
    h = hashlib.sha256()
    h.update(compute_hash.encode())
    h.update((goal or "").encode())
    h.update((description or "").encode())
    return h.hexdigest()


def get_compute(key: str):
    """Return cached (classification, results) or None."""
    return _compute_cache.get(key)


def set_compute(key: str, value) -> None:
    _compute_cache[key] = value


def get_narrative(key: str):
    """Return cached narrative dict or None."""
    return _narrative_cache.get(key)


def set_narrative(key: str, value) -> None:
    _narrative_cache[key] = value
