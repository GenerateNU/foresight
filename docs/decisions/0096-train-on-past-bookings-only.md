# 0096. Training uses booked rooms up to yesterday; manager rates on future nights still count

**Status:** Accepted · **Date:** 2026-12-05 · Amends [0076](0076-booked-rooms-only-and-manager-rows.md)

## Context
A retrain read every booked night up to the last one booked, which can be
months ahead. A night still ahead is only partly sold, so its early bookings
may not show the price it ends at. The backtest already stopped at yesterday,
so training and its test saw different data. A manager rate is different: "this
night should be €165" is a complete price however far off the night is.

## Decision
- **Booked rooms stop at yesterday in the hotel's city**
  ([0023](0023-stay-nights-are-local-dates.md)). `prepare_training` caps the
  `end` it gives `training_data` there, and an earlier `end` still wins.
- **Manager rates keep the caller's `end`.** A rate on a future night is still
  a row, so `with_manager_rows` is unchanged.
- **`check_trainable` stops at yesterday too**, so a window with no past
  booked nights is refused before a job is queued, not after.
- **The backtest is unchanged**; it already stopped at yesterday.

## Consequences
- A retrain no longer sees how future nights are selling. It learns them from
  past nights' bookings, the calendar, events and holidays, and from manager
  rates.
- A future night's manager rate weighs 1. `with_manager_rows` weighs a rate at
  25% of its night's booked rooms, at least 1, and a future night no longer
  has booked rooms in the training rows. Before, a partly sold night gave its
  rate a higher weight, on a count that wasn't final either. Left as is.
- A version's `data_end` is the last past booked night, or the last night
  with a manager rate if that is later.
- Yesterday moves with the clock, so a retrain tomorrow uses one more night
  than one today, as the backtest does.
