import { Link } from 'react-router-dom'
import { Wordmark } from './SiteNav'

export function SiteFooter() {
  return (
    <footer data-band className="mt-auto bg-ink text-on-dark">
      <div className="mx-auto flex max-w-7xl flex-col gap-8 px-6 py-12 sm:flex-row sm:items-end sm:justify-between">
        <div className="max-w-sm">
          <Wordmark dark />
          <p className="mt-3 text-sm text-on-dark-muted">
            Turn scattered client messages into a brief you can stand behind. Every requirement links back to the client’s own words.
          </p>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
          <Link to="/analyze" className="hover:text-accent">Instant analysis</Link>
          <Link to="/projects" className="hover:text-accent">Projects</Link>
          <Link to="/how-it-works" className="hover:text-accent">How it works</Link>
          <Link to="/login" className="hover:text-accent">Sign in</Link>
        </nav>
      </div>
    </footer>
  )
}
