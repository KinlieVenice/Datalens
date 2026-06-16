"""Two-tier cache, now Redis-backed (Phase 3b) with an in-process fallback.

  compute_key   = sha256(file_bytes + pipeline_version)      # Pass 1 + all engines
  narrative_key = sha256(compute_hash + goal + description)  # Pass 2 only

Values are JSON-serialized into Redis with a TTL. If Redis is unreachable, we
fall back to a process-local dict so the app still works (the streaming feature
does require Redis, but a plain /analyze call shouldn't hard-fail without it).
`pipeline_version` is in the compute key so a logic/prompt change invalidates
stale results. (Per-user scoping + encryption arrive with auth in Phase 7.)
"""

from __future__ import annotations

import hashlib
import json

from core import redis_client
from shared.pipeline_version import PIPELINE_VERSION

_TTL_SECONDS = 3600

# Process-local fallback used only when Redis is unreachable.
_local_compute: dict[str, object] = {}
_local_narrative: dict[str, object] = {}


def compute_key(file_bytes: bytes, goal: str = "", description: str = "") -> str:
    """Key for the compute tier (Pass 1 + engines).

    Now includes goal + description because Pass 1 is goal-aware (it tailors the
    aggregations and the primary breakdown to the goal). Same file+goal → hit;
    a different goal re-tailors. `pipeline_version` invalidates on logic changes.
    """
    h = hashlib.sha256()
    h.update(file_bytes)
    h.update(PIPELINE_VERSION.encode())
    h.update((goal or "").encode())
    h.update((description or "").encode())
    return "compute:" + h.hexdigest()


def narrative_key(compute_hash: str, goal: str, description: str) -> str:
    """Key for the cheap, goal-dependent narrative (Pass 2 only)."""
    h = hashlib.sha256()
    h.update(compute_hash.encode())
    h.update((goal or "").encode())
    h.update((description or "").encode())
    return "narr:" + h.hexdigest()


def _get(key: str, local: dict):
    try:
        raw = redis_client.sync_client().get(key)
        return json.loads(raw) if raw else None
    except Exception:  # noqa: BLE001 — Redis down → use local fallback
        return local.get(key)


def _set(key: str, value, local: dict) -> None:
    try:
        redis_client.sync_client().set(key, json.dumps(value, default=str), ex=_TTL_SECONDS)
    except Exception:  # noqa: BLE001 — Redis down → use local fallback
        local[key] = value


def get_compute(key: str):
    """Return cached [classification, results] or None."""
    return _get(key, _local_compute)


def set_compute(key: str, value) -> None:
    _set(key, value, _local_compute)


def get_narrative(key: str):
    """Return cached narrative dict or None."""
    return _get(key, _local_narrative)


def set_narrative(key: str, value) -> None:
    _set(key, value, _local_narrative)
