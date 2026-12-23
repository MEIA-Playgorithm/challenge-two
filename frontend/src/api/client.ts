// The helpers that every route function uses to call the backend.
import { API_URL } from "../config";

export class RequestError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(detail);
  }
}

// ?state=loading, slow or error previews that screen state.
type PreviewState = "loading" | "slow" | "error" | null;
function previewState(): PreviewState {
  const s = new URLSearchParams(window.location.search).get("state");
  return s === "loading" || s === "slow" || s === "error" ? s : null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const state = previewState();
  if (state === "loading") return new Promise<T>(() => {});
  if (state === "slow") await new Promise((resolve) => window.setTimeout(resolve, 7000));
  if (state === "error") throw new RequestError(503, "The backend did not answer. This is the error preview (?state=error).");
  let res: Response;
  try {
    res = await fetch(API_URL + path, init);
  } catch {
    throw new RequestError(0, `The backend at ${API_URL} did not answer.`);
  }
  if (!res.ok) {
    let detail = res.statusText || `Status ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
      else if (body.detail !== undefined) detail = JSON.stringify(body.detail);
    } catch {
      // the answer is not JSON: keep the status text
    }
    throw new RequestError(res.status, detail);
  }
  return (await res.json()) as T;
}

export const getJson = <T>(path: string) => request<T>(path);

export const postJson = <T>(path: string, body: unknown) =>
  request<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

// Builds "?a=1&b=2" from the given values and skips the empty ones.
export function query(params: Record<string, string | number | null | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== null && v !== undefined) q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : "";
}
