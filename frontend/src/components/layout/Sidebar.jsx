import { NavLink, useLocation } from 'react-router-dom'
import logoOnLight from '../../assets/brand/logo-on-light.svg'
import calendarIcon from '../../assets/sidebar/calendar.svg'
import inboxIcon from '../../assets/sidebar/inbox.svg'
import pricingRulesIcon from '../../assets/sidebar/pricing-rules.svg'
import reportsIcon from '../../assets/sidebar/reports.svg'
import settingsIcon from '../../assets/sidebar/settings.svg'
import signalsIcon from '../../assets/sidebar/signals.svg'
import todayIcon from '../../assets/sidebar/today.svg'
import SignOutButton from '../../features/auth/SignOutButton.jsx'
import { useAuth } from '../../features/auth/useAuth.js'
import { USE_MOCKS } from '../../lib/config.js'
import { cx } from '../../lib/cx.js'

const NAV = [
  { to: '/today', label: 'Today', icon: todayIcon, preview: true },
  { to: '/calendar', label: 'Calendar', icon: calendarIcon, also: '/nights/' },
  { to: '/inbox', label: 'Inbox', icon: inboxIcon, preview: true },
  { to: '/signals', label: 'Signals', icon: signalsIcon, preview: true },
  { to: '/reports', label: 'Reports', icon: reportsIcon, preview: true },
  { to: '/pricing-rules', label: 'Pricing rules', icon: pricingRulesIcon, preview: true },
  { to: '/settings', label: 'Settings', icon: settingsIcon, preview: true },
  { to: '/upload', label: 'Upload data' },
]

/** The signed-in navigation, with unfinished routes visible when running the demo. */
export default function Sidebar() {
  const { pathname } = useLocation()
  const { hotel } = useAuth()

  return (
    <aside className="sticky top-0 hidden h-screen w-58 shrink-0 flex-col overflow-y-auto border-r border-stone-100 bg-white p-4 md:flex">
      <div className="mb-8 px-2">
        <img src={logoOnLight} alt="Foresight" width="163" height="34" className="h-auto w-40" />
      </div>
      <nav aria-label="Main navigation" className="flex flex-col gap-1">
        {NAV.filter(({ preview }) => USE_MOCKS || !preview).map(({ to, label, icon, also, preview }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cx(
                'relative flex min-h-10 items-center gap-2 rounded-control px-3 py-2 text-sm focus-visible:ring-2 focus-visible:ring-focus',
                isActive || (also && pathname.startsWith(also))
                  ? 'bg-brand-selected font-medium text-brand-primary before:absolute before:left-0 before:h-4 before:w-0.5 before:rounded-full before:bg-focus'
                  : 'text-stone-600 hover:bg-stone-50',
              )
            }
          >
            {icon && <img src={icon} alt="" width="20" height="20" className="shrink-0" />}
            {label}
            {preview && <span className="ml-auto text-[10px] text-stone-600" title="Not fully implemented yet">Preview</span>}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto rounded-control bg-linear-to-br from-brand-primary to-brand-panel-3 px-3 py-3 text-white">
        <p className="truncate text-sm font-medium">{hotel.name}</p>
        {hotel.city?.name && <p className="text-xs">{hotel.city.name}</p>}
      </div>
      <SignOutButton variant="ghost" className="mt-2 justify-start" />
    </aside>
  )
}
