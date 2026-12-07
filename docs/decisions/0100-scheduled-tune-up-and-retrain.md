# 0100. The scheduler tunes daily and retrains every TRAIN_EVERY_DAYS days

**Status:** Accepted · **Date:** 2026-12-02 · Amends [0054](0054-hosted-on-render.md),
[0069](0069-daily-tune-up.md), [0077](0077-scheduled-jobs.md)

## Context
A manager rate saved on the night page shows on the calendar straight away,
but the model only learns from it when a retrain or tune-up runs, and nothing
started either one. `SCHEDULED_TRAINING` was off, so the daily routine only
refreshed events. [0069](0069-daily-tune-up.md)'s daily tune-up was to come
from a cron outside the app, which was never set up, and it would have needed a
sign-in besides Google. On Render's free plan the instance slept after 15
idle minutes, so a scheduler couldn't run on time. How much memory a retrain
needed on Render wasn't known; on a laptop, hotel 1's last one peaked at
1,684 MB.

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
- **At most 2 scheduled tries of a kind fail per day** (`MAX_ATTEMPTS`): the
  run and one retry an hour later. Then it waits for the next day's
  `SCHEDULE_HOUR`. A job that always fails, or runs the server out of memory
  and is failed on restart, would otherwise retry every hour, and each crash
  empties every hotel's queue.
- **No tune-up on a retrain day.** A tune-up isn't due once a scheduled
  retrain was queued since `SCHEDULE_HOUR` last passed and is queued, running
  or done (`job_repo.count_jobs_since`). The retrain already learns the
  manager's rates (0076). A failed retrain doesn't count, so the tune-up still
  runs that day. Checking only the round the retrain was queued in isn't
  enough: the next check, 15 minutes later, would queue a tune-up behind it.
- **Below 5 manager rates the tune-up skips itself**, as before; the job
  succeeds and other hotels still run. A hotel with no active model is
  skipped until the next check, as any job that can't start.
- **`render.yaml` turns on both** `SCHEDULED_TRAINING` and `SCHEDULED_TUNING`.
- **The service moves to Render's Standard plan** (`plan: 1c-2g`, 1 CPU and
  2 GB), so it doesn't sleep and has room to train.
- **Deploys overlap on a paid plan**: Render starts the new instance before
  stopping the old, so the three changes 0077 listed for a paid plan are made:
  - On shutdown no queued job starts, and a running one gets up to 280 s to
    finish (`worker.shutdown`), under `maxShutdownDelaySeconds: 300`.
  - Startup waits 6 minutes, longer than that delay, then fails only the
    unfinished jobs this process doesn't hold and that weren't created in the
    last minute. Until then a kind the old instance left unfinished is busy,
    and the scheduler tries again at its next check.
  - A partial unique index, `uq_jobs_one_unfinished_per_kind`, allows one
    queued or running job per hotel and kind, except file uploads. Both
    instances run the scheduler during the overlap, and the read-then-insert
    check alone can let both queue the same job.

## Alternatives
- **Manual only.** Someone has to remember to call `/train` or `/tune`.
- **A full retrain every day.** It learns the rates too (0076), but training
  is the heaviest job, and a day's new rates change little of what it learns.
- **A tune-up only.** The base would never learn new bookings or events.
- **A cron outside the app** (0069). It would need a sign-in besides Google
  and can't join the in-memory queue, as 0077 found.

## Consequences
- **A scheduled retrain that fails doesn't block that day's tune-up**, so the
  manager's rates are still learned on the old base. The retrain retries once,
  then waits for the next day, and keeps trying daily until it works.
- A retrain that fails twice in a day is only retried the next day. Check the
  `jobs` table, or start one by hand, if it keeps failing.
- The first check after deploying retrains every hotel, since none has a
  scheduled retrain yet. Tune-ups start the next time `SCHEDULE_HOUR` passes,
  which is the same day when deploying before that hour.
- A tune-up activates without an accuracy check (0069), now every day.
- A manual rollback (`POST /models/{id}/activate`) lasts until the next
  scheduled tune-up or retrain, which activates a new version. Turn off
  `SCHEDULED_TUNING` to hold one.
- The first scheduled retrain on Standard (hotel 1, 50,225 rows) peaked at
  317 MB and took 470 s. On a laptop the same kind of run peaked at 1,684 MB
  in 100 s: the EBM fits in parallel workers, one per core, so more cores use
  more memory and finish sooner. 2 GB leaves room. Every hotel retrains at the
  same hour, so their peaks add up; each version's `peak_memory_mb` shows how
  close that gets. If a retrain runs out of memory, it fails twice and waits
  for the next day.
- A retrain takes about 8 minutes, longer than the 280 s shutdown waits, so a
  deploy during one cuts it off. It is failed and retried an hour later, which
  uses one of that day's 2 tries. Avoid deploying backend changes around
  `SCHEDULE_HOUR` on a retrain day.
- A job cut off by a deploy is failed 6 minutes after the new instance starts,
  and can be started again, as before.
