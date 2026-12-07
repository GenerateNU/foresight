/** Labels screens that use sample data and have no live workflow. */
export default function PreviewNotice({ children }) {
  return (
    <p className="rounded-control bg-brand-selected px-4 py-3 text-sm text-brand-primary">
      <strong>Demo preview · Not fully implemented yet.</strong> {children}
    </p>
  )
}
