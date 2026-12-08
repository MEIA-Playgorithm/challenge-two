import { apiUrl } from "../config/env";

// Sends a request to the backend. Returns the response if it is OK;
// otherwise throws an Error with the message from the API.
export async function request(path: string, init: RequestInit = {}) {
    let response: Response;
    try {
        response = await fetch(`${apiUrl}${path}`, init);
    } catch (err) {
        if (init.signal?.aborted) throw err;
        throw new Error("The backend is not reachable");
    }
    if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        // FastAPI sends a string for its own errors and a list of {msg} for invalid input.
        const detail = Array.isArray(body.detail) ? body.detail.map((item: { msg: string }) => item.msg).join(". ") : body.detail;
        throw new Error(detail ?? `Backend: HTTP ${response.status}`);
    }
    return response;
}
