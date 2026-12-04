import { Link } from 'react-router-dom'
import PageHeader from '../../components/layout/PageHeader.jsx'
import Badge from '../../components/ui/Badge.jsx'
import Button from '../../components/ui/Button.jsx'
import Card from '../../components/ui/Card.jsx'
import { cx } from '../../lib/cx.js'
import PreviewNotice from './PreviewNotice.jsx'
import { REQUESTS } from './requests.js'

const METRICS = [
  { label: 'ADR, next 30 nights', value: '€241', note: '↑ €18 vs last year' },
  { label: 'Pickup, last 24 hours', value: '+31', note: 'room nights' },
  { label: 'Added by Foresight, MTD', value: '€24,850', note: '↑ 21% vs August' },
]

const CHANGES = [
  { name: 'Westlife added a show on 3 Oct', detail: 'Ticketmaster and 3Arena', status: 'Needs approval', tone: 'warning' },
  { name: 'Booking surge for 15 to 16 Sep', detail: 'Pickup 3.1× normal', status: '+€60 and +€10 applied', tone: 'success' },
  { name: 'Dublin Marathon weekend', detail: 'Higher event demand expected', status: '+€10 on 2 nights', tone: 'success' },
]

const OCCUPANCY = [99, 99, 96, 79, 95, 100, 98, 92, 96, 98, 95, 98, 85, 86]
const DAY_LABELS = ['Thu', 'Fri', 'Sat', 'Sun', 'Mon', 'Tue', 'Wed']

/** The Figma Today dashboard with sample KPIs, activity, and occupancy. */
export default function TodayPreview() {
  return (
    <div className="space-y-4 px-4 py-6 lg:px-8">
      <PageHeader eyebrow="Thursday, 10 September 2026" title="Good morning, Sally" actions={
        <div className="flex flex-wrap gap-2">
          <Badge tone="warning">Westlife at 3Arena tonight</Badge>
          <Badge tone="warning">EUROCORR at CCD</Badge>
        </div>
      } />
      <PreviewNotice>Occupancy, revenue, and activity are sample figures.</PreviewNotice>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="bg-linear-to-br from-focus via-brand-primary to-brand-panel-3 p-4 text-white shadow-sm">
          <p className="text-sm">Occupancy, next 7 nights</p>
          <p className="mt-1 text-3xl font-medium">96.2%</p>
          <span aria-hidden="true" className="mt-2 block h-3 w-1/2 rounded-full bg-white" />
        </Card>
        {METRICS.map(({ label, value, note }) => (
          <Card key={label} className="p-4 shadow-sm">
            <p className="text-sm text-stone-600">{label}</p>
            <p className="my-1 text-3xl font-medium">{value}</p>
            <Badge tone={note.startsWith('↑') ? 'success' : 'neutral'}>{note}</Badge>
          </Card>
        ))}
      </div>

      <div className="grid gap-3 xl:grid-cols-3">
        <Card className="p-5 shadow-sm xl:col-span-2">
          <h2 className="font-medium">While you were away</h2>
          <p className="text-xs text-stone-600">Sample overnight activity</p>
          <dl className="my-4 flex flex-wrap gap-x-8 gap-y-3">
            <div>
              <dt className="text-xs text-stone-600">Projected from changes</dt>
              <dd className="text-2xl font-medium text-success-700">+€2,180</dd>
            </div>
            <div>
              <dt className="text-xs text-stone-600">Nights repriced</dt>
              <dd className="text-2xl font-medium">8</dd>
            </div>
            <div>
              <dt className="text-xs text-stone-600">New signals</dt>
              <dd className="text-2xl font-medium">3</dd>
            </div>
          </dl>
          <ul className="divide-y divide-stone-100 rounded-control border border-stone-100 bg-stone-25 px-3">
            {CHANGES.map(({ name, detail, status, tone }) => (
              <li key={name} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div>
                  <p className="text-sm font-medium">{name}</p>
                  <p className="text-xs text-stone-600">{detail}</p>
                </div>
                <Badge tone={tone}>{status}</Badge>
              </li>
            ))}
          </ul>
        </Card>

        <Card className="p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-medium">Waiting for you</h2>
            <Button href="/inbox" size="sm" variant="primary">Open inbox</Button>
          </div>
          <ul className="mt-2 divide-y divide-stone-100">
            {REQUESTS.map(({ name, summary }) => (
              <li key={name} className="space-y-1 py-3">
                <p className="text-sm font-medium">{name}</p>
                <p className="text-xs text-stone-600">{summary}</p>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="p-5 shadow-sm">
        <figure>
          <figcaption className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-medium">Next 14 nights</h2>
              <p className="text-xs text-stone-600">Percent sold per night. Orange marks a sold-out night.</p>
            </div>
            <Link className="text-sm text-brand-primary hover:underline" to="/calendar">Open calendar</Link>
          </figcaption>
          <div className="mt-3 overflow-x-auto">
            <ol className="grid min-w-160 grid-cols-14 gap-1 text-center">
              {OCCUPANCY.map((percent, index) => (
                <li key={index + 10} className={cx('space-y-1 rounded-control px-1 py-2 text-xs', index === 0 && 'bg-brand-selected')}>
                  <span className="block text-stone-600">{index === 0 ? 'Tonight' : DAY_LABELS[index % 7]}</span>
                  <span className="block font-medium">{index + 10}</span>
                  <span aria-hidden="true" className="mx-auto flex h-14 w-4 items-end overflow-hidden rounded-sm bg-brand-selected">
                    <span className={cx('w-full rounded-sm', percent === 100 ? 'bg-demand-dot-4' : 'bg-brand-primary')} style={{ height: `${percent}%` }} />
                  </span>
                  <span className="block">{percent}%</span>
                </li>
              ))}
            </ol>
          </div>
        </figure>
      </Card>
    </div>
  )
}
