# 0094. Google sign-in returns to the host it started on

**Status:** Accepted · **Date:** 2026-12-01 · Amends [0040](0040-google-sign-in-cookie-sessions.md), [0093](0093-frontend-on-vercel-api-behind-rewrite.md)

## Context
Since [0093](0093-frontend-on-vercel-api-behind-rewrite.md), `GOOGLE_REDIRECT_URI`
is the Vercel rewrite's callback. Signing in on the API's own `/docs`
(`onrender.com`) then fails with `mismatching_state`. The flow's state is in a
cookie on `onrender.com`, but Google sends the browser back to the Vercel site,
which doesn't have that cookie. The two hosts are different sites under public
suffixes, so no cookie can cover both. Google lets one OAuth client register
several redirect URIs.

## Decision
- **`GOOGLE_REDIRECT_URI` takes one or more URIs, comma-separated.** The name
  doesn't change, so a single value works as before.
- **Login picks the URI whose host is the one the browser is on.** That is
  `X-Forwarded-Host` behind the Vercel rewrite and `Host` on the API itself. If
  none matches, it uses the first URI. The URI is still chosen from configured
  values and never built from the request, so the reason in 0040 still applies.
  A forged header can only pick another configured URI, which breaks that
  person's own sign-in and nothing else.
- **The callback needs no change.** Authlib saves the chosen URI with the state
  and sends the same one when it exchanges the code.
- **Production lists the Vercel callback first**, then optionally the
  `onrender.com` one. Every URI listed must be registered on the Google client.

## Consequences
- Sign-in on `onrender.com/docs` works when its callback is listed.
- After the callback, the browser still goes to `FRONTEND_URL`. When sign-in
  started on `onrender.com`, the session cookie is there and the frontend still
  looks signed out. Go back to `onrender.com/docs` by hand.
- Each new host (preview deployments, a custom domain) needs its callback added
  to both the setting and the Google client.
