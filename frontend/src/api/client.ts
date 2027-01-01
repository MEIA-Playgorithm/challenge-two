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

// Answers that stay good while the page is open: the same question about the same game gives the same answer. So a page
// that the coach opens again, or that loaded in the background, is there at once. An error is not kept.
const kept = new Map<string, Promise<unknown>>();
const values = new WeakMap<Promise<unknown>, { value: unknown }>();
const MOST = 200;

function keep<T>(key: string, load: () => Promise<T>): Promise<T> {
  if (previewState()) return load();
  const old = kept.get(key) as Promise<T> | undefined;
  if (old) return old;
  const call = load();
  kept.set(key, call);
  if (kept.size > MOST) kept.delete(kept.keys().next().value!);
  call.then(
    (value) => values.set(call, { value }),
    () => kept.get(key) === call && kept.delete(key),
  );
  return call;
}

export const getKept = <T>(path: string) => keep(path, () => getJson<T>(path));

export const postKept = <T>(path: string, body: unknown) => keep(`${path} ${JSON.stringify(body)}`, () => postJson<T>(path, body));

// The value of a kept answer that is already here, so that a page can show it in its first frame.
export const readyValue = <T>(call: Promise<T>) => values.get(call) as { value: T } | undefined;

// A new model version changes the answers.
export const forgetAnswers = () => kept.clear();

// Forgets the answers after a call that changes them.
export async function thenForget<T>(call: Promise<T>): Promise<T> {
  const value = await call;
  forgetAnswers();
  return value;
}

// Builds "?a=1&b=2" from the given values and skips the empty ones.
export function query(params: Record<string, string | number | null | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== null && v !== undefined) q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : "";
}
