import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { getRecommendations } from '../../api/recommendations.js'
import caretLeft from '../../assets/night/caret-left.svg'
import caretRight from '../../assets/night/caret-right.svg'
import PageHeader from '../../components/layout/PageHeader.jsx'
import Button from '../../components/ui/Button.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import ErrorState from '../../components/ui/ErrorState.jsx'
import LoadingState from '../../components/ui/LoadingState.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { formatRoomType } from '../../lib/format.js'
import { useAuth } from '../auth/useAuth.js'
import ColorByChips from './ColorByChips.jsx'
import WeekGrid from './WeekGrid.jsx'
import { WEEKS, buildWeeks, rangeLabel, ratesByNight, toISODate } from './calendarUtils.js'

/**
 * The Calendar screen: five weeks at a time, the first page starting Monday of this week.
 * The arrows page forward and back by five weeks; the page number lives in `?page=` so a
 * refresh or a link keeps it. Each page asks for its nights from tonight on in one call,
 * and the API prices any night it hasn't priced yet, so every future page has rates.
 * Past nights show grey. It owns "color by" and the page, and passes everything down.
 */
export default function CalendarPage() {
  const today = new Date()
  const [mode, setMode] = useState('price-level')
  const [params, setParams] = useSearchParams()
  const { hotel } = useAuth()

  const page = Math.max(0, Number.parseInt(params.get('page') ?? '0', 10) || 0)
  const weeks = buildWeeks(today, WEEKS, page * WEEKS)
  const gridStart = weeks[0][0].date
  const gridEnd = weeks.at(-1).at(-1).date
  const tonight = toISODate(today)
  // Only page 0 holds past nights; skip them so the call starts tonight.
  const start = gridStart < tonight ? tonight : gridStart

  const { data, error, loading, reload } = useAsync(`${hotel.id}:${start}:${gridEnd}`, () =>
    getRecommendations(hotel.id, { start, end: gridEnd }),
  )
  const byDate = useMemo(() => ratesByNight(data ?? []), [data])
  const first = data?.[0]

  /** Moves to page `next`, leaving `?page=` off for the first page. */
  const goTo = (next) => setParams(next === 0 ? {} : { page: String(next) })

  return (
    <div className="flex h-full flex-col gap-4 px-8 py-6">
      <PageHeader
        eyebrow={first ? `${formatRoomType(first.roomType)} room · rates before VAT` : null}
        title={rangeLabel(gridStart, gridEnd)}
        actions={
          <>
            <ColorByChips value={mode} onChange={setMode} />
            <div className="ml-2 flex items-center gap-1">
              <Button
                size="icon"
                aria-label="Previous five weeks"
                disabled={page === 0}
                onClick={() => goTo(page - 1)}
              >
                <img src={caretLeft} alt="" width="16" height="16" />
              </Button>
              <Button size="icon" aria-label="Next five weeks" onClick={() => goTo(page + 1)}>
                <img src={caretRight} alt="" width="16" height="16" />
              </Button>
            </div>
          </>
        }
      />

      {error ? (
        <ErrorState title="Couldn't load prices" error={error} onRetry={reload} />
      ) : loading ? (
        <LoadingState label="Pricing these nights…" />
      ) : byDate.size === 0 ? (
        <EmptyState title="No rates for these nights" message="The model returned no rates for this range." />
      ) : (
        <WeekGrid weeks={weeks} byDate={byDate} mode={mode} />
      )}
    </div>
  )
}
