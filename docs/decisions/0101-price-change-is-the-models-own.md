# 0101. A night's price change compares the model's rate with its own last one

**Status:** Accepted · **Date:** 2026-12-07

## Context
The calendar can color each night by whether its rate went up or down, but
`GET /hotels/{id}/recommendations` only sent the newest snapshot, so there
was nothing to compare with. A night can also have the manager's rate, which
the calendar shows beside the model's but never in its place. We had to
decide what a change is measured against.

## Decision
- **Each night carries `previous_rate` and `previous_priced_at`,** from the
  snapshot just before the one returned, ordered like the newest one
  (`created_at`, then `id`). A night priced during the request compares with
  the snapshot it replaced.
- **Only the model's rates count.** The manager's rate is never the earlier
  rate, and setting one is never a change. The calendar's main number is the
  model's, so the color matches what the cell shows.
- **The snapshot just before, not the last one with a different rate.** Both
  are null on a night's first snapshot, and on a past night priced now,
  which has no snapshot.
- No migration: snapshots are only added, so every earlier rate is still
  there.

## Consequences
- A future night is priced again each day it's shown, usually at the same
  rate, so most nights show no change and the color marks the days the
  model's price moved.
- Moving the manager's rate into the cell later would need this rule
  revisited.
