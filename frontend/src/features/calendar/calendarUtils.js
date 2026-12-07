const MONTHS = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
]
const WEEKDAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

/** Column headings for the grid, Monday first. */
export const WEEKDAY_HEADERS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

/** "2026-10-17". Built by hand because Date#toISOString converts to UTC and can shift the day. */
export function toISODate(date) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

/** "Saturday 17 October". */
export function longDate(isoDate) {
  const d = new Date(`${isoDate}T00:00:00`)
  return `${WEEKDAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`
}

/** Whole days from today to `isoDate`; negative if it's in the past. */
export function daysOut(isoDate, today = new Date()) {
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  const target = new Date(`${isoDate}T00:00:00`)
  return Math.round((target - start) / 86_400_000)
}

/**
 * The month `offset` months after the one `today` is in, as weeks of 7 Monday first. Days
 * before the 1st are `null`, so the 1st falls under its weekday; the last week stops at
 * the month's last day. Each day is `{ date, label }`, `label` being the day of the month.
 */
export function buildMonth(today, offset = 0) {
  const first = new Date(today.getFullYear(), today.getMonth() + offset, 1)
  const year = first.getFullYear()
  const month = first.getMonth()
  const daysInMonth = new Date(year, month + 1, 0).getDate()
  const blanks = (first.getDay() + 6) % 7 // getDay(): Sunday = 0

  const days = Array(blanks).fill(null)
  for (let d = 1; d <= daysInMonth; d++) {
    days.push({ date: toISODate(new Date(year, month, d)), label: String(d) })
  }

  const weeks = []
  for (let i = 0; i < days.length; i += 7) weeks.push(days.slice(i, i + 7))
  return weeks
}

/** The recommendations keyed by night, for the grid to look each day up. */
export function ratesByNight(recommendations) {
  return new Map(recommendations.map((rec) => [rec.date, rec]))
}

/**
 * Which of 5 price buckets (1 cheapest .. 5 dearest) a rate falls in, relative to the nights shown.
 */
export function priceLevel(rate, min, max) {
  if (max === min) return 3
  return Math.min(5, 1 + Math.floor(((rate - min) / (max - min)) * 5))
}

const LEFTOVER_LINE = 'Smaller effects combined'

/**
 * The `count` largest named factors by size, each in whole euros on its own, for the hover
 * card's "Biggest reasons". They don't add up to the rate and aren't meant to; night detail
 * shows the full breakdown. Returns `{ detail, shown, sign }` like roundForDisplay.
 */
export function biggestFactors(factors, count = 3) {
  return factors
    .filter((f) => f.detail !== LEFTOVER_LINE)
    .sort((a, b) => Math.abs(b.amount) - Math.abs(a.amount))
    .slice(0, count)
    .map((f) => ({
      detail: f.detail,
      shown: Math.abs(f.amount) < 1 ? 0 : Math.round(f.amount),
      sign: f.amount < 0 ? -1 : 1,
    }))
}

/**
 * The factors in whole euros that add up to the rate the card shows (docs/decisions/0065).
 * Each amount is rounded; one under €1 counts as 0 and shows as "<€1". What rounding
 * leaves over goes to "Smaller effects combined", or the biggest factor if the API sent
 * none. Returns `{ detail, shown, sign }`: `shown` is whole euros, 0 meaning "<€1",
 * and `sign` is +1 or -1 for which way it moved the rate.
 */
export function roundForDisplay(rate, baseline, factors) {
  const lines = factors.map((f) => ({
    detail: f.detail,
    shown: Math.abs(f.amount) < 1 ? 0 : Math.round(f.amount),
    sign: f.amount < 0 ? -1 : 1,
  }))
  if (lines.length === 0) return lines

  const sum = lines.reduce((total, line) => total + line.shown, 0)
  const leftover = Math.round(rate) - Math.round(baseline) - sum
  const target = lines.find((line) => line.detail === LEFTOVER_LINE) ?? lines[0]
  target.shown += leftover
  if (target.shown !== 0) target.sign = Math.sign(target.shown)
  return lines
}

/** The night page's factor groups, in the order it shows them. */
const FACTOR_GROUPS = ['Day and season', 'Booking timing', 'Events', 'Holidays', 'Combined effects', 'Other']

/**
 * Which group a factor belongs to, read from its words since the API sends no group. The
 * words come from backend/foresight/services/recommendations/explanation.py: pairs are
 * joined with " with ", days ahead start "booking", holidays mention "public holiday",
 * and day of week and month are plain names.
 */
function factorGroup(detail) {
  if (detail.includes(' with ')) return 'Combined effects'
  if (detail.startsWith('booking ')) return 'Booking timing'
  if (detail.includes('public holiday')) return 'Holidays'
  if (WEEKDAYS.includes(detail) || MONTHS.includes(detail)) return 'Day and season'
  if (detail.includes('event')) return 'Events'
  return 'Other'
}

/**
 * Display lines from roundForDisplay, grouped for the night page: `{ groups, leftover }`.
 * `groups` is `[{ name, lines }]` in FACTOR_GROUPS order, empty ones left out, each
 * group's lines largest first. `leftover` is the "Smaller effects combined" line, or null;
 * it belongs to no group, so the page shows it last.
 */
export function groupFactors(lines) {
  const leftover = lines.find((line) => line.detail === LEFTOVER_LINE) ?? null
  const byGroup = Map.groupBy(
    lines.filter((line) => line !== leftover),
    (line) => factorGroup(line.detail),
  )
  const groups = FACTOR_GROUPS.filter((name) => byGroup.has(name)).map((name) => ({
    name,
    lines: byGroup.get(name).sort((a, b) => Math.abs(b.shown) - Math.abs(a.shown)),
  }))
  return { groups, leftover }
}

/** The ISO date `days` after `isoDate` (negative for before). */
export function addDays(isoDate, days) {
  const d = new Date(`${isoDate}T00:00:00`)
  return toISODate(new Date(d.getFullYear(), d.getMonth(), d.getDate() + days))
}

/** "Fri 4", for the previous and next night buttons. */
export function shortDay(isoDate) {
  const d = new Date(`${isoDate}T00:00:00`)
  return `${WEEKDAYS[d.getDay()].slice(0, 3)} ${d.getDate()}`
}

/** "December 2026", for the night page's breadcrumb. */
export function monthLabel(isoDate) {
  const d = new Date(`${isoDate}T00:00:00`)
  return `${MONTHS[d.getMonth()]} ${d.getFullYear()}`
}
