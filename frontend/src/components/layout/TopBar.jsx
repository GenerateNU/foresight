import { NavLink } from 'react-router-dom'
import { useAuth } from '../../features/auth/useAuth.js'
import { USE_MOCKS } from '../../lib/config.js'
import { cx } from '../../lib/cx.js'

const VIEWS = [
  { to: '/today', label: 'Today', preview: true },
  { to: '/calendar', label: 'Calendar' },
]

/** The bar above every signed-in page: the hotel's name and city, and the Today / Calendar switch. */
export default function TopBar() {
  const { hotel } = useAuth()

  return (
    <header className="flex h-16 items-center justify-between border-b border-stone-100 bg-white px-8">
      <div className="flex items-baseline gap-3">
        <span className="text-base font-medium">{hotel.name}</span>
        {hotel.city?.name && <span className="text-xs text-stone-500">{hotel.city.name}</span>}
      </div>

      <div className="flex rounded-control bg-brand-selected p-0.5 text-sm">
        {VIEWS.filter(({ preview }) => USE_MOCKS || !preview).map(({ to, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cx('rounded-control px-4 py-1.5 focus-visible:ring-2 focus-visible:ring-focus', isActive ? 'bg-white text-brand-primary' : 'text-stone-500')
            }
          >
            {label}
          </NavLink>
        ))}
      </div>
    </header>
  )
}
