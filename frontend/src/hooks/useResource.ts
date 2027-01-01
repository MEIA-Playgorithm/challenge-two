import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { readyValue, RequestError } from "../api";

export type Resource<T> = {
  status: "loading" | "ok" | "error";
  data: T | null;
  error: RequestError | null;
  elapsed: number; // seconds since the call started, for calls that take long
  retry: () => void;
};

// Runs an API call when its inputs change. Keeps the last answer on screen while a new one loads. An answer that is
// already here is on screen before the first paint, so nothing flashes.
export function useResource<T>(call: () => Promise<T>, deps: unknown[]): Resource<T> {
  const [state, setState] = useState<{ status: Resource<T>["status"]; data: T | null; error: RequestError | null }>({
    status: "loading",
    data: null,
    error: null,
  });
  const [elapsed, setElapsed] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const callRef = useRef(call);
  callRef.current = call;

  useLayoutEffect(() => {
    let live = true;
    const start = Date.now();
    setElapsed(0);
    const answer = callRef.current();
    const ready = readyValue(answer);
    if (ready) {
      setState({ status: "ok", data: ready.value, error: null });
      return;
    }
    setState((s) => ({ ...s, status: "loading", error: null }));
    const timer = window.setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 1000);
    answer
      .then((data) => live && setState({ status: "ok", data, error: null }))
      .catch((e: unknown) => {
        const err = e instanceof RequestError ? e : new RequestError(500, String(e));
        if (live) setState((s) => ({ ...s, status: "error", error: err }));
      })
      .finally(() => window.clearInterval(timer));
    return () => {
      live = false;
      window.clearInterval(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, attempt]);

  const retry = useCallback(() => setAttempt((a) => a + 1), []);
  return { ...state, elapsed, retry };
}
