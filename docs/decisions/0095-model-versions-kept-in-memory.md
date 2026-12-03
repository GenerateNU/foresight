# 0095. Loaded model versions stay in memory

**Status:** Accepted · **Date:** 2026-12-02 · Builds on [0008](0008-models-stored-in-postgres.md), [0029](0029-every-training-run-is-a-new-version.md), [0078](0078-tune-up-keeps-what-was-shown-and-points-to-its-base.md)

## Context
Every request that priced a night fetched the model's 7.7 MB artifact from
Postgres, about 3.7 s against Neon, then threw it away. Turning the bytes into
a model takes 0.01 s, so nearly all the cost was the fetch. Pricing still
happens on the first load of each day, after a new version is activated, and
after a hotel's city or coordinates change. A daily tune-up makes a new
version every day.

## Decision
- **`load_model` keeps loaded versions in memory, keyed by model id.** A
  version never changes once saved (0029), so a copy can't go stale and
  nothing needs to clear it. A new active version has a new id, so it is
  loaded fresh.
- **A tune-up is kept with its base attached, and the base is kept under its
  own id.** A new tune-up of a loaded base fetches only its correction.
- **A tune-up puts its fitted model in memory when it's saved**, so the first
  calendar load after it fetches nothing.
- **At most `MODEL_CACHE_SIZE` versions (default 4)**, least recently used
  dropped first. That covers the active version, the one it replaced, and a
  base with its tune-up.
- **In the process, not a shared store.** Production runs one uvicorn worker,
  so one cache serves every user. Postgres stays the only lasting copy.

## Consequences
- Each version is fetched once per server process instead of once per
  request.
- A restart, deploy or sleep empties the cache, so the first request after
  one still fetches the model.
- Several workers or servers would each keep their own cache and fetch once
  each.
- Every caller gets the same model object, so nothing may change a loaded
  model.
- Two requests that miss at the same moment both fetch the artifact. Harmless,
  and rare with one worker.
- Many active hotels would push each other's models out of a cache of 4;
  raising it costs memory on a free plan.
