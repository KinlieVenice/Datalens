"""FastAPI app: a single /analyze endpoint that runs the pipeline.

Phase 1 demo surface — no UI needed. Open http://localhost:8000/docs and try
the endpoint with a CSV. Run with: `uvicorn app.main:app --reload`.
"""

from __future__ import annotations

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile

from core import pipeline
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


@app.get("/health")
def health() -> dict:
    """Liveness check — useful now and required once we add the load balancer."""
    return {"status": "ok"}


@app.post("/analyze")
async def analyze(file: UploadFile = File(...)) -> dict:
    """Accept a CSV upload and return the full JSON report.

    Returns 400 (with a clear message) for input that fails validation;
    502 if the LLM call fails.
    """
    file_bytes = await file.read()
    try:
        return pipeline.run(file_bytes)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — Phase 6 adds retries/fallbacks/breaker
        raise HTTPException(
            status_code=502, detail=f"Analysis failed: {exc}"
        ) from exc
