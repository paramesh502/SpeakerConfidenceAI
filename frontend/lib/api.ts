/**
 * Thin client for the FastAPI backend.
 *
 * In dev the backend is reverse-proxied via `next.config.js` so the
 * frontend can always call `/api/*` regardless of where it's deployed.
 */

export interface Marker {
  word: string;
  start: number;
  end: number;
}

export interface PredictResponse {
  text: string;
  score_percent: number;
  score_normalised: number;
  rule_score: number;
  ml_score: number | null;
  level: "Low" | "Medium" | "High";
  best_model: string;
  explanation: string;
  probabilities: Record<string, number> | null;
  labels: Record<string, string>;
  markers: { low: Marker[]; high: Marker[] };
  stats: { word_count: number; low_count: number; high_count: number };
  error?: string;
}

export async function predict(text: string): Promise<PredictResponse> {
  const res = await fetch("/api/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) {
    const msg = await res.text().catch(() => res.statusText);
    throw new Error(`Prediction failed (${res.status}): ${msg}`);
  }
  return res.json();
}

export async function backendInfo() {
  try {
    const r = await fetch("/api/info");
    if (!r.ok) return null;
    return r.json();
  } catch {
    return null;
  }
}
