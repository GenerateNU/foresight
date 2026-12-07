# 0095. An upload reports every bad file, and each job lists its skipped rows

**Status:** Accepted · **Date:** 2026-12-06 · Amends [0052](0052-one-upload-route-and-a-queue-per-hotel.md), [0047](0047-bookings-and-cancellations.md)

## Context
An upload stopped at the first bad file ([0052](0052-one-upload-route-and-a-queue-per-hotel.md)),
so a manager with three bad files had to upload three times to find them all.
A bad row was skipped and counted ([0047](0047-bookings-and-cancellations.md)),
but which row and why only went to the server logs, which the manager can't
see.

## Decision
- **Every file is tried.** An upload with any bad file is still one 422 and
  queues nothing. The error names each bad file with its reason, joined by
  `; `, so `detail` stays a string.
- **Each file job's `params` hold `skipped_rows`** next to `skipped`: the first
  20 bad rows as `line N: reason`, like `line 3: wrong number of fields`. A
  clean file has an empty list, so the keys are always the same.
- The line is where the row ends, as Python's CSV reader counts it. A quoted
  value spanning several lines reports its last line.
- Rows past the first 20 are still counted in `skipped` and logged.

## Consequences
- One upload shows every problem file.
- A manager can find and fix the rows that were left out without asking for
  the logs.
- Reasons are the parser's messages. Some repeat the bad value, like an
  unreadable date. Guest columns are never read, so no guest data is stored.
- Showing `skipped_rows` on the upload page is a frontend follow-up.
