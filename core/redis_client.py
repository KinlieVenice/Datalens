"""Redis connections — one sync client (cache + publishing progress) and one
async client (the SSE reader in the API).

Both come from REDIS_URL (default localhost). Kept in one module so the eventual
API/worker split (Phase 4) shares the exact same wiring.
"""

from __future__ import annotations

import os

import redis
import redis.asyncio as aioredis

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

_sync: redis.Redis | None = None
_async: aioredis.Redis | None = None


def sync_client() -> redis.Redis:
    """Blocking client — used by the cache and to XADD progress events."""
    global _sync
    if _sync is None:
        _sync = redis.from_url(REDIS_URL, decode_responses=True)
    return _sync


def async_client() -> aioredis.Redis:
    """Async client — used by the SSE endpoint to XREAD the progress stream."""
    global _async
    if _async is None:
        _async = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _async
