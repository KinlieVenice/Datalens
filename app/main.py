"""FastAPI app: a single /analyze endpoint that runs the pipeline.

Phase 1 demo surface — no UI needed. Open http://localhost:8000/docs and try
the endpoint with a CSV. Run with: `uvicorn app.main:app --reload`.
"""

from __future__ import annotations

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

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


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(...),
    description: str = Form("", description="Optional: what this dataset is (e.g. 'monthly Visayas sales')"),
    goal: str = Form("", description="Optional: what to focus on (e.g. 'compare by region')"),
) -> dict:
    """Accept a CSV upload (+ optional description/goal) and return the report.

    The description and goal sharpen the narrative and key the narrative cache,
    so re-running with a new goal only re-runs the cheap Pass 2. Returns 400 for
    input that fails validation; 502 if the analysis fails unexpectedly.
    """
    file_bytes = await file.read()
    try:
        return pipeline.run(file_bytes, goal=goal, description=description)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — Phase 6 adds retries/fallbacks/breaker
        raise HTTPException(
            status_code=502, detail=f"Analysis failed: {exc}"
        ) from exc
