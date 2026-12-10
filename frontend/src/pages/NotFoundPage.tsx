import { ButtonLink } from '../components/ui/Button'

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-24 sm:px-6">
      <p className="eyebrow mb-4 text-accent-ink">404</p>
      <h1 className="text-5xl leading-none font-bold sm:text-7xl">
        Not stated. <span className="accent-serif">Not found.</span>
      </h1>
      <p className="mt-5 text-lg text-muted">This page doesn’t exist. It may have been moved, or the link is incomplete.</p>
      <div className="mt-8 flex flex-wrap gap-3">
        <ButtonLink to="/">Back to home</ButtonLink>
        <ButtonLink to="/analyze" variant="secondary">Analyse a chat</ButtonLink>
      </div>
    </div>
  )
}
