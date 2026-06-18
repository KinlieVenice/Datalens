// Calls the FastAPI backend. In dev, /api is proxied to :8000 (see vite.config.js).

const EVENT_TYPES = [
  "status",
  "notes",
  "meta",
  "kpis",
  "trend",
  "anomalies",
  "tables",
  "charts",
  "narrative",
  "done",
];

// Synchronous one-shot (kept as a fallback / for /docs parity).
export async function analyze(file, description, goal) {
  const form = new FormData();
  form.append("file", file);
  form.append("description", description || "");
  form.append("goal", goal || "");

  const res = await fetch("/api/analyze", { method: "POST", body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Analysis failed");
  }
  return res.json();
}

// Streaming: POST to start a job, then open an SSE stream of progress events.
// `onEvent(type, data)` fires per section (kpis, charts, …, narrative, done);
// `onError(message)` fires on failure. Returns the EventSource so the caller can
// close it if needed.
export async function analyzeStream(file, description, goal, { onEvent, onError }) {
  const form = new FormData();
  form.append("file", file);
  form.append("description", description || "");
  form.append("goal", goal || "");

  let jobId;
  try {
    const res = await fetch("/api/analyze/stream", { method: "POST", body: form });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || "Analysis failed");
    }
    jobId = (await res.json()).job_id;
  } catch (e) {
    onError(e.message);
    return null;
  }

  const es = new EventSource(`/api/events/${jobId}`);
  for (const type of EVENT_TYPES) {
    es.addEventListener(type, (ev) => {
      onEvent(type, ev.data ? JSON.parse(ev.data) : {});
      if (type === "done") es.close();
    });
  }
  // Server-sent 'error' events carry data; native connection errors don't
  // (EventSource auto-reconnects on those, resuming via Last-Event-ID).
  es.addEventListener("error", (ev) => {
    if (ev.data) {
      onError(JSON.parse(ev.data).detail);
      es.close();
    }
  });
  return es;
}
