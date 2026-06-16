"""FastAPI app: a single /analyze endpoint that runs the pipeline.

Phase 1 demo surface — no UI needed. Open http://localhost:8000/docs and try
the endpoint with a CSV. Run with: `uvicorn app.main:app --reload`.
"""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import redis.exceptions as redis_exc
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from core import pipeline, redis_client
from core.metadata import ValidationError

# Load GEMINI_API_KEY (and model overrides) from .env in local dev.
load_dotenv()

app = FastAPI(
    title="DataLens",
    description="Upload a business spreadsheet, get KPIs, charts, and an "
    "AI-written summary. The AI only sees a few sample rows; Python does all "
    "the math.",
    version="0.1.0",
)

# Dev CORS — the Vite dev server (and a built frontend) can call the API
# directly. The Vite proxy also avoids CORS in `npm run dev`; this is a
# belt-and-suspenders default. Tighten `allow_origins` before any real deploy.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    """Liveness check — useful now and required once we add the load balancer."""
    return {"status": "ok"}


def _require_context(description: str, goal: str) -> None:
    """Both description and goal are required — they give the AI business context."""
    if not (description or "").strip() or not (goal or "").strip():
        raise HTTPException(
            status_code=400, detail="A dataset description and an analysis goal are both required."
        )


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(...),
    description: str = Form(..., description="What this dataset is (e.g. 'monthly Visayas sales')"),
    goal: str = Form(..., description="What to focus on (e.g. 'compare by region')"),
) -> dict:
    """Accept a CSV upload + required description/goal and return the report.

    The description and goal give the AI business context and tailor the
    aggregations/breakdowns/narrative. Returns 400 for input that fails
    validation; 502 if the analysis fails unexpectedly.
    """
    _require_context(description, goal)
    file_bytes = await file.read()
    try:
        return pipeline.run(file_bytes, goal=goal, description=description)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — Phase 6 adds retries/fallbacks/breaker
        raise HTTPException(
            status_code=502, detail=f"Analysis failed: {exc}"
        ) from exc


# ── Streaming flow (Phase 3b) ────────────────────────────────────────────────
# POST /analyze/stream kicks off the pipeline in the background and returns a
# job_id; the pipeline publishes progress to the Redis Stream progress:{job_id};
# GET /events/{job_id} (SSE) forwards those events to the browser. Because the
# events are durably written to a Stream, there's no lost-event race if the SSE
# connection opens slightly late, and reconnects resume via Last-Event-ID.

_STREAM_TTL = 3600


def _process(job_id: str, file_bytes: bytes, goal: str, description: str) -> None:
    """Run the (blocking) pipeline, publishing each stage to the job's stream."""
    r = redis_client.sync_client()
    stream = f"progress:{job_id}"

    def publish(event: str, data) -> None:
        r.xadd(stream, {"event": event, "data": json.dumps(data, default=str)})

    try:
        pipeline.run(file_bytes, goal=goal, description=description, publish=publish)
    except ValidationError as exc:
        publish("error", {"detail": str(exc)})
    except Exception as exc:  # noqa: BLE001
        publish("error", {"detail": f"Analysis failed: {exc}"})
    finally:
        r.expire(stream, _STREAM_TTL)


@app.post("/analyze/stream")
async def analyze_stream(
    file: UploadFile = File(...),
    description: str = Form(...),
    goal: str = Form(...),
) -> dict:
    """Start a streaming analysis; returns a job_id to open the SSE stream with."""
    _require_context(description, goal)
    file_bytes = await file.read()
    job_id = uuid4().hex
    # Run the blocking pipeline off the event loop so the response returns now.
    asyncio.get_running_loop().run_in_executor(
        None, _process, job_id, file_bytes, goal, description
    )
    return {"job_id": job_id}


@app.get("/events/{job_id}")
async def events(job_id: str, request: Request) -> StreamingResponse:
    """SSE: forward the job's progress events to the browser (resumable)."""
    stream = f"progress:{job_id}"

    async def gen():
        r = redis_client.async_client()
        # EventSource auto-sends Last-Event-ID on reconnect → resume from there.
        last_id = request.headers.get("last-event-id") or "0"
        while True:
            if await request.is_disconnected():
                break
            try:
                # Block < the client's ~5s read ceiling. XREAD still returns the
                # instant an event is published; this is only the idle cap.
                resp = await r.xread({stream: last_id}, block=3000, count=20)
            except (redis_exc.TimeoutError, asyncio.TimeoutError):
                # No new data within the window — benign; keep the SSE warm.
                yield ": keepalive\n\n"
                continue
            except Exception as exc:  # noqa: BLE001 — a real connection problem
                yield f"event: error\ndata: {json.dumps({'detail': f'stream error: {exc}'})}\n\n"
                return
            if not resp:
                yield ": keepalive\n\n"  # comment line keeps the connection warm
                continue
            for _stream, entries in resp:
                for entry_id, fields in entries:
                    last_id = entry_id
                    yield f"id: {entry_id}\nevent: {fields['event']}\ndata: {fields['data']}\n\n"
                    if fields["event"] in ("done", "error"):
                        return

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
