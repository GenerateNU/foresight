import PageHeader from '../components/layout/PageHeader.jsx'
import EmptyState from '../components/ui/EmptyState.jsx'
import { USE_MOCKS } from '../lib/config.js'

/** Stand-in for screens that are designed but not built yet. */
export default function PlaceholderPage({ title }) {
  return (
    <div className="space-y-6 px-8 py-8">
      <PageHeader title={title} />
      <EmptyState title="Not fully implemented yet" message={USE_MOCKS ? "This screen is included in the demo navigation. Its workflow is still in development." : "This screen is still in development."} />
    </div>
  )
}
