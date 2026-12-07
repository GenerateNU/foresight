import { useState } from 'react'
import PageHeader from '../../components/layout/PageHeader.jsx'
import Badge from '../../components/ui/Badge.jsx'
import Button from '../../components/ui/Button.jsx'
import Card from '../../components/ui/Card.jsx'
import Chip from '../../components/ui/Chip.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { cx } from '../../lib/cx.js'
import { formatEuro } from '../../lib/format.js'
import PreviewNotice from './PreviewNotice.jsx'
import { REQUESTS } from './requests.js'

const ROOMS = ['Double', 'Twin', 'Family', 'Superior']
const VIEWS = ['Needs approval', 'Auto-applied', 'History']

/** A browsable preview of the Inbox using sample requests and read-only rates. */
export default function InboxPreview() {
  const [view, setView] = useState(VIEWS[0])
  const [selected, setSelected] = useState(0)
  const request = REQUESTS[selected]

  return (
    <div className="space-y-4 px-4 py-6 lg:px-8">
      <PageHeader title="Inbox" />
      <PreviewNotice>These are sample requests. Approval, decline, and sending rates to the PMS are unavailable.</PreviewNotice>
      <div className="flex flex-wrap gap-2 border-b border-stone-200 pb-3" aria-label="Inbox views">
        {VIEWS.map((label) => (
          <Chip key={label} selected={view === label} onClick={() => setView(label)}>
            {label === VIEWS[0] ? `${label} ${REQUESTS.length}` : label}
          </Chip>
        ))}
      </div>

      {view === VIEWS[0] ? (
        <div className="grid items-start gap-4 lg:grid-cols-[minmax(15rem,1fr)_2fr]">
          <Card className="divide-y divide-stone-100 overflow-hidden p-0! shadow-sm">
            {REQUESTS.map(({ name, summary }, index) => (
              <button
                key={name}
                type="button"
                aria-pressed={index === selected}
                onClick={() => setSelected(index)}
                className={cx('block w-full px-4 py-3 text-left focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus', index === selected ? 'bg-brand-selected' : 'hover:bg-stone-50')}
              >
                <span className="block text-sm font-medium">{name}</span>
                <span className="block text-xs text-stone-600">{summary}</span>
              </button>
            ))}
          </Card>
          <Card className="p-5 shadow-sm">
            <article className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h2 className="text-xl font-medium">{request.name}</h2>
                <Button size="sm" variant="ghost" disabled>Decline</Button>
              </div>
              <p className="text-sm text-stone-600">{request.reason}</p>
              <div className="flex flex-wrap gap-2">
                {request.sources.map((source) => <Badge key={source} tone="brand">{source}</Badge>)}
              </div>
              <dl className="grid gap-2 sm:grid-cols-3">
                {[
                  ['Projected extra revenue', request.revenue],
                  ['Comp set median', request.median],
                  ['Booked since announced', request.booked],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-control border border-stone-100 p-3">
                    <dt className="text-xs text-stone-600">{label}</dt>
                    <dd className="text-xl font-medium">{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="flex items-center justify-between gap-2 rounded-control bg-stone-50 p-2">
                <span className="px-2 text-sm font-medium">Suggested rates</span>
                <Button size="sm" variant="primary" disabled>Approve all</Button>
              </div>
              {request.nights.map(({ date, rates, proposed }) => (
                <section key={date} className="space-y-2">
                  <h3 className="text-sm font-medium">{date}</h3>
                  <ul className="divide-y divide-white overflow-hidden rounded-control">
                    {rates.map((rate, index) => {
                      const next = proposed[index]
                      const change = Math.round((next / rate - 1) * 100)
                      return (
                        <li key={ROOMS[index]} className="grid grid-cols-[1fr_auto_auto_auto] items-center gap-3 bg-brand-selected px-3 py-2 text-sm">
                          <span>{ROOMS[index]}</span>
                          <span className="text-stone-600">{formatEuro(rate)}</span>
                          <span className="rounded-control border border-focus px-2 py-1 text-brand-primary">{formatEuro(next)}</span>
                          <Badge tone={change > 0 ? 'success' : 'warning'}>{change > 0 ? '+' : ''}{change}%</Badge>
                        </li>
                      )
                    })}
                  </ul>
                </section>
              ))}
            </article>
          </Card>
        </div>
      ) : (
        <EmptyState title={view === 'History' ? 'No sample history' : 'No sample auto-applied changes'} message="This view is included for the demo." />
      )}
    </div>
  )
}
