// Helpers shared by every route function. With VITE_USE_MOCK on, a route answers from the mock layer (./mock);
// with it off, a route calls the backend with getJson or postJson.
import { API_URL } from "../config";
import { BOS } from "./mock/facts";

export class RequestError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(detail);
  }
}

// ?state=loading|empty|error|slow|offline previews the screen states without a backend.
export type PreviewState = "loading" | "empty" | "error" | "slow" | "offline" | null;
export function previewState(): PreviewState {
  const s = new URLSearchParams(window.location.search).get("state");
  return s === "loading" || s === "empty" || s === "error" || s === "slow" || s === "offline" ? s : null;
}

export function respond<T>(make: () => T, opts: { empty?: () => T; delay?: number } = {}): Promise<T> {
  const state = previewState();
  if (state === "loading") return new Promise<T>(() => {});
  const delay = state === "slow" ? 7000 : (opts.delay ?? 220);
  return new Promise<T>((resolve, reject) => {
    window.setTimeout(() => {
      if (state === "error") return reject(new RequestError(503, "The backend did not answer. This is the error preview (?state=error)."));
      try {
        resolve(state === "empty" && opts.empty ? opts.empty() : make());
      } catch (e) {
        const err = e as { status?: number; detail?: string };
        reject(new RequestError(err.status ?? 500, err.detail ?? String(e)));
      }
    }, delay);
  });
}

export function checkTeam(teamId: string) {
  if (teamId !== BOS) throw { status: 404, detail: `The prototype data covers the Boston Celtics only, not team ${teamId}.` };
}

// Live mode. ?state=loading, slow and error work here too; empty and offline are mock-only.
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
