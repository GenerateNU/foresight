import { cx } from '../../lib/cx.js'

/** A pill-shaped toggle, e.g. a filter. `selected` fills it in. */
export default function Chip({ selected = false, className, ...props }) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={cx(
        'rounded-chip border px-3 py-1 text-sm transition-colors focus-visible:ring-2 focus-visible:ring-focus',
        'disabled:cursor-not-allowed disabled:opacity-40',
        selected
          ? 'border-brand-selected bg-brand-selected text-brand-primary'
          : 'border-stone-200 bg-white text-stone-600 hover:bg-stone-25',
        className,
      )}
      {...props}
    />
  )
}
