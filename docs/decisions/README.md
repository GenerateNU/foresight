# Decision records

One decision per file: what we chose, why, and what it rules out. Read the
relevant record before changing the code it describes. To change a decision,
add a new record that supersedes the old one and update the old record's
status; don't rewrite history.

## Format

```
# NNNN. Title
**Status:** Accepted | Superseded by NNNN · **Date:** YYYY-MM-DD
## Context      — the problem and constraints
## Decision     — what we chose
## Consequences — what follows, including trade-offs
```

Number files sequentially (`0027-short-title.md`) and add them to the index.

## Index

| # | Decision | Area |
|---|---|---|
| [0001](0001-ebm-pricing-model.md) | Explainable Boosting Machine is the pricing model | ML |
| [0002](0002-predict-rate-in-currency.md) | Predict the nightly rate in currency | ML |
| [0003](0003-sample-weighting.md) | Weight training nights by occupancy (superseded by 0076) | ML |
| [0004](0004-exclude-free-nights.md) | Exclude free and staff nights from training | ML |
| [0005](0005-conformal-confidence-interval.md) | Conformal confidence interval, 80% by default (superseded by 0085) | ML |
| [0006](0006-uncertainty-alongside-interval.md) | Report model uncertainty alongside the interval (superseded by 0082) | ML |
| [0007](0007-shared-feature-builder.md) | One feature builder for training and serving | ML |
| [0008](0008-models-stored-in-postgres.md) | Store trained models in Postgres | ML / database |
| [0009](0009-one-model-per-hotel.md) | One model per hotel, one active at a time | ML / database |
| [0010](0010-hotel-airport-codes.md) | ~~Hotels store both IATA and ICAO airport codes~~ (superseded by 0017) | database |
| [0011](0011-pydantic-at-boundaries.md) | ~~Pydantic only at boundaries, named Request/Response~~ (superseded by 0015) | schemas |
| [0012](0012-layered-architecture.md) | Four layers, each calling only the one below | architecture |
| [0013](0013-one-transaction-per-unit-of-work.md) | Only the request and the job runner commit | architecture |
| [0014](0014-services-raise-domain-errors.md) | Services raise domain errors; one place maps them to HTTP | architecture |
| [0015](0015-schemas-in-route-modules.md) | HTTP schemas live in the route that uses them | routes |
| [0016](0016-services-split-by-role.md) | Services are split into domain, adapters, ingest and ml | services |
| [0017](0017-cities-are-the-market.md) | Cities are the market every signal belongs to | data model |
| [0018](0018-idempotent-upserts.md) | Every outside write is an upsert on a natural key | data model |
| [0019](0019-events-merged-across-sources.md) | Events are merged across sources; raw sightings are kept | data model |
| [0020](0020-jobs-in-the-api-process.md) | ~~Long work runs as jobs inside the API, through the API only~~ (superseded by 0052) | jobs |
| [0021](0021-one-ingest-job-per-signal.md) | ~~One ingest job per signal; the dates decide refresh or backfill~~ (superseded by 0052) | jobs |
| [0022](0022-no-retries-resume-instead.md) | No automatic retries; jobs commit per chunk and record where to resume | jobs |
| [0023](0023-stay-nights-are-local-dates.md) | A stay night is a local date in the city's timezone | data model |
| [0024](0024-weather-for-future-nights.md) | ~~Weather for future nights: forecast, then typical weather~~ (superseded by 0051) | ML |
| [0025](0025-migrations.md) | Linear migrations that always roll back | database |
| [0026](0026-no-authentication.md) | The API has no authentication | API |
| [0027](0027-neon-postgres.md) | Postgres is hosted on Neon; pooled for the app, direct for migrations | database |
| [0028](0028-train-and-serve-on-ingested-data.md) | Training and recommendations use only ingested data | ML |
| [0029](0029-every-training-run-is-a-new-version.md) | Every training run is a new, described version | ML |
| [0030](0030-schema-descriptions-and-examples.md) | Every field is described; examples are built from the fields | API |
| [0031](0031-pms-reports-for-training.md) | ~~Guestline reports used for training~~ (superseded by 0037) | data |
| [0032](0032-events-on-a-night-follow-the-model.md) | The events shown for a night follow the model's rule (restored by 0055) | API |
| [0033](0033-data-freshness-rules.md) | ~~Freshness comes from jobs; the service decides what's stale~~ (superseded by 0039) | API |
| [0034](0034-snapshot-only-when-changed.md) | ~~A snapshot is saved only when the model, rate or range changed~~ (superseded by 0038) | data model |
| [0035](0035-users-keyed-on-google-id.md) | Users are identified by their Google account id | data model |
| [0036](0036-operator-commands-in-cli.md) | Operator commands live in `cli.py` and commit once | architecture |
| [0037](0037-three-guestline-reports.md) | Three Guestline reports, uploaded daily | data |
| [0038](0038-recommendations-reused-while-inputs-hold.md) | A recommendation is stored when made, and reused while its inputs hold | data model |
| [0039](0039-freshness-reports-dates-only.md) | Freshness reports dates only, recommendations included | API |
| [0040](0040-google-sign-in-cookie-sessions.md) | Google sign-in, with a signed session cookie | API / auth |
| [0041](0041-events-in-the-model.md) | Events reach the model; nights no backfill covered are unknown (restored by 0055) | ML |
| [0042](0042-how-the-backtest-judges-the-model.md) | The backtest judges the model against baselines and smaller input sets | ML |
| [0043](0043-manager-feedback-is-versioned.md) | Manager feedback is added to, never changed | data model |
| [0044](0044-train-on-feedback-given-after-the-night.md) | Training uses feedback given after the night: its rate, and a weight (superseded by 0071) | ML |
| [0045](0045-refit-on-every-row.md) | The kept model is refit on every row; the holdout only sets the interval and scores | ML |
| [0046](0046-record-training-cost.md) | Every version records its fit's time and peak memory | ML |
| [0047](0047-bookings-and-cancellations.md) | Bookings and cancellations are stored as Guestline gives them | data model |
| [0048](0048-rooms-booked-rebuilt-when-asked.md) | How full a night was is rebuilt when asked (superseded by 0082) | data model |
| [0049](0049-booking-pace-measured-before-served.md) | ~~Booking pace is measured in the backtest before it's served~~ (superseded by 0050) | ML |
| [0050](0050-drop-flights-and-booking-pace.md) | Flights, competitor rates and booking pace are removed | ML / data model |
| [0051](0051-calendar-only-model.md) | The model reads only the calendar until experiments say otherwise (events back in 0055) | ML |
| [0052](0052-one-upload-route-and-a-queue-per-hotel.md) | One upload route for every hotel CSV, and a job queue per hotel | jobs / API |
| [0053](0053-drop-base-rate.md) | Room types have no base rate | data model |
| [0055](0055-events-back-in-the-model.md) | Events are back in the model, counted from when PredictHQ first saw them | ML |
| [0054](0054-hosted-on-render.md) | The backend is hosted on Render's free plan (Standard since 0100) | operations |
| [0064](0064-fonts-served-from-the-app.md) | Fonts are served from the app, not Google Fonts | frontend |
| [0065](0065-breakdowns-rounded-to-add-up.md) | Breakdowns are rounded so they add up | frontend |
| [0066](0066-popups-placed-by-floating-ui.md) | Popups are placed by Floating UI | frontend |
| [0056](0056-lead-days-input.md) | Days booked ahead is a model input, trained on booked rooms | ML |
| [0067](0067-night-before-holiday-input.md) | The night before a public holiday is a model input, worked out from the date | ML |
| [0068](0068-manager-sends-the-rate-they-chose.md) | The manager sends the rate they chose; the verdict is worked out from it | API |
| [0069](0069-daily-tune-up.md) | A daily tune-up corrects the active model with the manager's rates | ML |
| [0070](0070-one-off-nights-teach-the-model-nothing.md) | A night tagged one-off teaches the model nothing | ML |
| [0071](0071-manager-rate-is-the-target-everywhere.md) | The manager's rate is the target in every retrain and tune-up, and comes back with the recommendation | ML |
| [0072](0072-tune-up-learns-untouched-nights-as-unchanged.md) | The tune-up also learns the nights the manager left alone, as "no change" | ML |
| [0073](0073-how-the-backtest-judges-the-tune-up.md) | The tuning backtest replays the tune-up after N days of manager rates | ML |
| [0074](0074-only-past-nights-are-no-change.md) | Only past nights the manager left alone count as "no change"; the tuning backtest can use a synthetic manager | ML |
| [0075](0075-correction-ignores-month.md) | The tune-up's correction never sees `month` (reversed for now by 0076; open) | ML |
| [0076](0076-booked-rooms-only-and-manager-rows.md) | Train on booked rooms only; manager feedback as booked-room rows; prices before VAT | ML / API |
| [0077](0077-scheduled-jobs.md) | Routine jobs are scheduled inside the API process | jobs / operations |
| [0078](0078-tune-up-keeps-what-was-shown-and-points-to-its-base.md) | Untouched nights keep the rate the manager was shown; a tune-up points to its base | ML / database |
| [0079](0079-one-main-room-type-double-room-only.md) | The model prices one product: DOUBLE, room only | ML / database |
| [0080](0080-actual-and-forecast-removed.md) | Actual & Forecast is no longer read; its table is kept for now (dropped by 0091) | ingest / database |
| [0081](0081-weather-removed.md) | Weather is removed; its table is kept for now (dropped by 0091) | ingest / database |
| [0082](0082-dead-code-removed.md) | Unused pieces are removed: uncertainty, rate basis, booking curves, feedback flags, total rooms | ML / API / database |
| [0083](0083-holidays-from-the-library-only.md) | Every holiday input comes from the `holidays` library; school holidays are dropped | ML |
| [0084](0084-no-fingerprint-no-price-job.md) | Snapshots are matched on their stored inputs; prices aren't saved ahead | ML / jobs |
| [0085](0085-no-range-train-on-every-row.md) | No price range; the served model trains once on every row | ML / API |
| [0086](0086-remove-unread-fields-and-room-type-routes.md) | Unread fields, the room-type routes and single-use abstractions are removed | ML / API / database |
| [0087](0087-backfills-newest-first-no-alignment.md) | Events backfills always walk newest first; the alignment report is removed | ingest / API |
| [0088](0088-one-docstring-style.md) | One Google docstring style, no module docstrings, box banners, no decision numbers in comments | conventions |
| [0089](0089-services-grouped-by-feature.md) | Services are grouped into one folder per feature; `domain/`, `ingest/`, `adapters/` and `signals/` are gone | structure |
| [0090](0090-no-room-type-in-requests.md) | Requests no longer name a room type; feedback takes it from the snapshot | API |
| [0091](0091-cancellations-removed.md) | Cancellations are no longer read; the retired tables are dropped | ingest / database |
| [0092](0092-snapshots-trusted-from-change-times.md) | A snapshot is trusted from change times, not by rebuilding its inputs | ML / database |
| [0093](0093-frontend-on-vercel-api-behind-rewrite.md) | The frontend is on Vercel and reaches the API through a `/api` rewrite, keeping the cookie same-site | deploy |
| [0094](0094-one-google-callback-per-host.md) | Google sign-in returns to the callback on the host it started on; `GOOGLE_REDIRECT_URI` takes several | auth / deploy |
| [0095](0095-report-every-bad-file-and-skipped-rows.md) | An upload reports every bad file in one 422; each job lists its first 20 skipped rows | ingest / API |
| [0096](0096-train-on-past-bookings-only.md) | Training uses booked rooms up to yesterday; manager rates on future nights still count | ML |
| [0097](0097-old-manager-rates-fade.md) | Old manager rates can count less, by a half-life; off by default, 360 days suggested | ML |
| [0098](0098-model-versions-kept-in-memory.md) | Keep loaded model versions in memory by id, once per server process | ML / serving |
| [0099](0099-dry-run-for-file-uploads.md) | `?dry_run=true` checks uploaded files and returns a summary each, saving nothing | ingest / API |
| [0100](0100-scheduled-tune-up-and-retrain.md) | The scheduler tunes daily and retrains every `TRAIN_EVERY_DAYS` days; Standard plan, deploys overlap safely | ML / jobs / deploy |
| [0101](0101-price-change-is-the-models-own.md) | A night's price change compares the model's rate with its own last snapshot; the manager's rate never counts | API / frontend |
