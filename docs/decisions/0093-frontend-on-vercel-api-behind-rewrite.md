# 0093. The frontend is on Vercel and reaches the API through a rewrite

**Status:** Accepted, amended by [0094](0094-one-google-callback-per-host.md) (a second callback for the bare API) · **Date:** 2026-12-01

## Context
The frontend is now hosted on Vercel (`foresight-three-taupe.vercel.app`) and
the API on Render (`foresight-api-9k0j.onrender.com`). Those are different
sites, so a `SameSite=lax` session cookie set by the API isn't sent with the
frontend's fetches. `none` would fix that but lets other sites send the cookie,
and there is no CSRF protection
([0054](0054-hosted-on-render.md), [0040](0040-google-sign-in-cookie-sessions.md)).
There is no custom domain to put both under.

## Decision
- **Vercel forwards `/api/*` to the Render API** (`frontend/vercel.json`), so
  the browser only ever talks to the Vercel site. The cookie is first-party and
  stays `SameSite=lax`.
- **The production build sets `VITE_API_URL=/api`.** `API_URL` may be a full
  URL (local dev) or a path on the same site; `apiUrl()` in `lib/config.js`
  builds request URLs from either.
- **Google sign-in goes through the rewrite too.** `GOOGLE_REDIRECT_URI` is
  `https://<vercel-site>/api/auth/google/callback`, registered on the Google
  OAuth client, because the OAuth state is kept in the cookie set on the Vercel
  site at `/api/auth/google/login`.
- **`FRONTEND_URL` is the Vercel site.** CORS still allows it, which is harmless
  now that requests are same-origin.
- **Vercel doesn't cache API responses** (`x-vercel-enable-rewrite-caching: 0`).
- **Every other path serves `index.html`**, so deep links like `/sign-in` load
  the app instead of a Vercel 404.

## Consequences
- The Render URL is written in `vercel.json`. If the service is renamed or
  moved, change it there.
- Vercel limits external rewrites (a request timeout, and possibly the body
  size). Long requests or large uploads may fail through the rewrite even
  though the API accepts them; uploads up to `UPLOAD_MAX_FILE_MB` need checking.
- Every API request takes an extra hop through Vercel.
- A custom domain later (app and API under one parent) can replace the rewrite
  without touching the cookie settings.
