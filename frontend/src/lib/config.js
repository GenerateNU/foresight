// Every setting that changes between machines, read once from env vars (see .env.example).
// Vite only exposes variables that start with VITE_.

/**
 * Where the backend lives: a full URL (`http://localhost:8000`) or a path on this site
 * (`/api`, which Vercel forwards to the API so the cookie stays same-site).
 */
export const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '')
/** Serve fake responses from src/api/mocks instead of calling the backend. */
export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === 'true'

/** The absolute URL of API `path` (starting with `/`), keeping any path in API_URL. */
export function apiUrl(path) {
  return new URL(API_URL + path, window.location.origin)
}
