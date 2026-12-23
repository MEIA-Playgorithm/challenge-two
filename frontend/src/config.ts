// The only place that reads the build-time settings (see .env.example).
// VITE_API_URL: the address of the backend.
export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
// VITE_NBA_CDN_URL: the address of the NBA image CDN (player photos and team logos).
export const NBA_CDN_URL: string = import.meta.env.VITE_NBA_CDN_URL ?? "https://cdn.nba.com";
