// Calls the FastAPI backend. In dev, /api is proxied to :8000 (see vite.config.js).

export async function analyze(file, description, goal) {
  const form = new FormData();
  form.append("file", file);
  form.append("description", description || "");
  form.append("goal", goal || "");

  const res = await fetch("/api/analyze", { method: "POST", body: form });
  if (!res.ok) {
    // Backend returns {detail: "..."} for 400/502 — surface that message.
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Analysis failed");
  }
  return res.json();
}
