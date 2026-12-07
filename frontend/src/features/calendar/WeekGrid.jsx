import DayCell from './DayCell.jsx'
import { PRICE_LEVEL_DOTS } from './colorModes.js'
import { WEEKDAY_HEADERS, priceLevel } from './calendarUtils.js'

/**
 * Lays the weeks out as a 7-column grid and hands each cell its night's recommendation.
 * A `null` day, before the month's 1st, is an empty slot with no box. The rows share
 * whatever height the page leaves, so the grid fits the screen.
 */
export default function WeekGrid({ weeks, byDate, mode }) {
  const rates = [...byDate.values()].map((r) => r.rate)
  const min = Math.min(...rates)
  const max = Math.max(...rates)

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {mode === 'price-level' && (
        <div className="mb-2 flex items-center justify-end gap-2 text-xs text-stone-600">
          <span>Lower rate</span>
          <span aria-hidden="true" className="flex items-center gap-1">
            {PRICE_LEVEL_DOTS.map((dot) => <span key={dot} className={`size-2 rounded-full ${dot}`} />)}
          </span>
          <span>Higher rate</span>
        </div>
      )}
      <div className="mb-2 grid grid-cols-7 gap-2 text-xs text-stone-500">
        {WEEKDAY_HEADERS.map((d) => (
          <span key={d}>{d}</span>
        ))}
      </div>
      <div className="grid min-h-0 flex-1 auto-rows-fr grid-cols-7 gap-2">
        {weeks.flatMap((week) =>
          week.map((day, i) => {
            if (!day) return <div key={`blank-${i}`} aria-hidden="true" />
            const rec = byDate.get(day.date)
            const context = { priceLevel: rec ? priceLevel(rec.rate, min, max) : 1 }
            return (
              <DayCell
                key={day.date}
                day={day}
                rec={rec}
                mode={mode}
                context={context}
              />
            )
          }),
        )}
      </div>
    </div>
  )
}
