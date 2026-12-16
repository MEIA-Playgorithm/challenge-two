// The only place that reads the build-time settings (see .env.example).
// VITE_USE_MOCK: "false" calls the backend; any other value, or none, uses the mock data.
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== "false";
// VITE_API_URL: the address of the backend.
export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
