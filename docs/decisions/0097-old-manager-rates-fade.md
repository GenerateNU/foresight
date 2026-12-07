# 0097. Old manager rates can count less, by a half-life

**Status:** Accepted · **Date:** 2026-12-04 · Amends [0076](0076-booked-rooms-only-and-manager-rows.md)

## Context
Every manager rate counted the same however old it was. Manager rates are a
large part of what the model learns from, so if the manager's pricing changes
over time, old rates keep pulling the model toward how they used to price.
Booked rooms are different: they are what guests paid, so they stay true.

## Decision
- **A manager rate's weight halves every `MANAGER_RATE_HALF_LIFE_DAYS`.** The
  weight is multiplied by `0.5 ** (age_days / half_life)`, with age counted
  from the day the rate was saved to today in the hotel's time.
- **The fade comes after the minimum of 1** in 0076, so an old rate can fall
  below 1. A rate set again on the same night is a new version, so its age
  starts again.
- **Retrains and tune-ups use the same fade** (`age_fade`). In a tune-up,
  nights the manager left alone stay at weight 1.
- **Off by default.** Unset means no fade: every weight is exactly what it
  was before. The fade only starts once the setting is set, so turning it on
  is a deliberate step for each environment.
- **360 days is the suggested half-life.** It is a guess, since there is no
  data yet to tune it. A year covers a full season, so last July's rate still
  counts for half when pricing this July. With 180 it would be down to a
  quarter.
- Booked rooms are never faded.

## Consequences
- Merging changes nothing until `MANAGER_RATE_HALF_LIFE_DAYS` is set.
- Once set, a rate one half-life old counts half as much, and two half-lives
  old a quarter.
- If the manager changes how they price, it takes about a year for the old
  rates to lose half their pull. Lower the half-life if that is too slow.
- Revisit the value once there are enough rates to compare retrains with
  different half-lives.
