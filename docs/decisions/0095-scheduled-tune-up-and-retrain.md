# 0095. The scheduler tunes daily and retrains every TRAIN_EVERY_DAYS days

**Status:** Accepted · **Date:** 2026-12-02 · Amends [0069](0069-daily-tune-up.md),
[0077](0077-scheduled-jobs.md)

## Context
A manager rate saved on the night page shows on the calendar straight away,
but the model only learns from it when a retrain or tune-up runs, and nothing
started either one. `SCHEDULED_TRAINING` was off, so the daily routine only
refreshed events. [0069](0069-daily-tune-up.md)'s daily tune-up was to come
from a cron outside the app, which was never set up, and it would have needed a
sign-in besides Google. The service is now on a paid Render plan, with the
memory to train.

## Decision
- **The tune-up joins the routine** ([0077](0077-scheduled-jobs.md)), after
  events and the retrain, once a day at `SCHEDULE_HOUR`, with
  `SCHEDULED_TUNING` on. It puts the new version live, as a manual one does by
  default. Its job is marked `scheduled`, like the others, so a manual tune-up
  doesn't move it.
- **A full retrain every `TRAIN_EVERY_DAYS` days** (7 by default), with
  `SCHEDULED_TRAINING` on: due once the last scheduled retrain is that many
  days old, at the same hour. The fixed hour, catching up and the 1-hour retry
  after a failure work as for daily jobs.
- **No tune-up on a retrain day.** A tune-up isn't due once a scheduled
  retrain was queued since `SCHEDULE_HOUR` last passed, finished or not
  (`job_repo.job_created_since`). The retrain already learns the manager's
  rates (0076). Checking only the round the retrain was queued in isn't
  enough: the next check, 15 minutes later, would queue a tune-up behind it.
- **Below 5 manager rates the tune-up skips itself**, as before; the job
  succeeds and other hotels still run. A hotel with no active model is
  skipped until the next check, as any job that can't start.
- **`render.yaml` turns on both** `SCHEDULED_TRAINING` and `SCHEDULED_TUNING`.

## Alternatives
- **Manual only.** Someone has to remember to call `/train` or `/tune`.
- **A full retrain every day.** It learns the rates too (0076), but training
  is the heaviest job, and a day's new rates change little of what it learns.
- **A tune-up only.** The base would never learn new bookings or events.
- **A cron outside the app** (0069). It would need a sign-in besides Google
  and can't join the in-memory queue, as 0077 found.

## Consequences
- **A scheduled retrain that fails also blocks that day's tune-up.** The
  retrain retries an hour later, so the rates are still learned that day
  unless it keeps failing.
- The first check after deploying retrains every hotel, since none has a
  scheduled retrain yet; tune-ups start the next day.
- A tune-up activates without an accuracy check (0069), now every day.
