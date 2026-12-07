# 0099. File uploads can be checked first with a dry run

**Status:** Accepted · **Date:** 2026-12-07 · Amends [0052](0052-one-upload-route-and-a-queue-per-hotel.md)

## Context
[0052](0052-one-upload-route-and-a-queue-per-hotel.md) chose no preview or
confirmation step: an upload is checked and queued in one request. The only
way to see what a Guestline export holds, or whether it was sent before, was
to upload it for real, which queues jobs and saves rows.

## Decision
- **`POST /hotels/{id}/ingest/files?dry_run=true`** runs the same checks as an
  upload: the same file limits (413), the same recognising and parsing, and
  the same one 422 naming every bad file
  ([0095](0095-report-every-bad-file-and-skipped-rows.md)).
- **It answers 200 with one summary per file:** the report, rows, `skipped`,
  `skipped_rows`, the first and last date, and `already_uploaded`. Nothing is
  queued or saved.
- **A flag, not a separate route**, so a dry run can't drift from what an
  upload checks. A real upload still answers 202 with its jobs.
- **`already_uploaded` means a file job not cancelled holds the same
  sha256.** A cancelled job never ran, so it saved nothing. A stopped or
  failed job may have saved some chunks, so it counts.
- A dry run is a check, not a reservation: an upload afterwards parses the
  files again.

## Consequences
- The manager can see what each file holds, and whether it's a repeat, before
  saving anything.
- `already_uploaded` is a hint. A repeat upload is still allowed and changes
  nothing (0052).
- The route has two response shapes; `/docs` lists the 200 one under
  `responses`.
