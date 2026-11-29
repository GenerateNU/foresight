# 0092. A snapshot is trusted from change times, not by rebuilding its inputs

**Status:** Accepted · **Date:** 2026-11-28 · Amends [0084](0084-no-fingerprint-no-price-job.md)

## Context
[0084](0084-no-fingerprint-no-price-job.md) reuses a night's latest snapshot
when it has the same model and the same inputs, compared directly. To compare,
every calendar load built every night's inputs first, even when nothing had
changed. On the production copy (about 1,400 events around the next 30 nights)
that took about 5 of the 6 seconds of a load from a laptop:

- each event's whole stored PredictHQ record was read (about 2.2 MB) to use
  three of its fields;
- the counted events were queried twice: once for the inputs, once for the
  events shown on each night.

Only a few things change what the model reads for a future night when it
prices: the active version, today's date (days booked ahead), the city's
events, and the hotel's city and coordinates. Bookings aren't read when
serving. Events are only written by events jobs, and every job records when it
finished.

## Decision
- **A future night's latest snapshot is returned as it is when all of these
  hold:**
  - it came from the active version;
  - it was made today, in the hotel's city;
  - no job of a kind in `INPUT_JOB_KINDS` (today: events) is running for any
    hotel in the city;
  - it was made after the newest such job finished in the city, whatever its
    status: one that stopped or failed may have saved some months; a
    cancelled one never ran;
  - it was made after `hotels.inputs_changed_at`.
- **The check uses change times only.** It reads the snapshots, one query per
  job kind on `jobs`, and the hotel; no inputs are built. A range that is all
  trusted reads no events and loads no model.
- **Otherwise the night is priced:** its inputs are built (only for the nights
  being priced) and, from today on, saved as a new snapshot. A night whose
  rebuilt inputs and model match its latest snapshot takes that snapshot's rate
  and explanation without loading the model, but still gets a new snapshot, so
  its time moves past the change and it is trusted again on the next load.
- **Past nights are unchanged:** the snapshot they have, or priced and not
  saved.
- **Times come from the database clock** on both sides: snapshots'
  `created_at`, jobs' `started_at` and `finished_at`, and
  `hotels.inputs_changed_at` are all `now()` in Postgres.
- **`hotels.inputs_changed_at`** is set when a hotel's `city_id`, `latitude` or
  `longitude` changes to a new value; saving the same value changes nothing.
  Existing hotels start NULL.
- **Building inputs reads only what the model uses.** `latest_payloads` takes
  the top-level fields to read (`predicthq.MODEL_FIELDS`) and Postgres returns
  just those; the whole record stays stored. The events shown on each night are
  spread from the events the inputs were built from (`spread_by_night`), so
  they're queried once. `events_by_night` goes, having no other caller.
- **Rule for new inputs:** any new source the model reads when pricing must add
  its job kind to `INPUT_JOB_KINDS`, or record its own change time and add it
  to the check. Otherwise its changes never reach the calendar until midnight.

## Consequences
- **A reload of an unchanged range does no pricing work.** Measured on the
  local copy of production: 0.01 s for 30 nights, against 0.2–0.4 s before
  (about 6 s from a laptop to Neon before).
- **The first load each day still prices every future night**, since days
  booked ahead change at midnight. So does the first load after an events job
  finishes, even one that changed nothing: one extra snapshot per night shown.
  Pricing ahead on a schedule would take this off the manager's first load;
  that's a separate decision.
- **While an events job runs, nothing is trusted:** each load prices the
  nights again, so a half-finished backfill is never frozen into a trusted
  snapshot. A job wrongly left running turns reuse off until it's marked
  failed (startup does this) or finished. Prices stay correct, just slower.
- **More snapshots:** up to one per night shown per change, plus one per day.
  Freshness reads only the newest snapshot's time, and the tune-up reads each
  night's latest, so identical extra rows don't change either.
- Training, the backtest and the tune-up read less from `event_observations`
  too: the same three fields instead of whole records. Their inputs are
  unchanged (checked against the previous code on the production copy: every
  serving and training input identical).
