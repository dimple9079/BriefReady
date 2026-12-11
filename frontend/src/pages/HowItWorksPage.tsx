import { ArrowRight, Cpu, ShieldCheck, Sparkles } from 'lucide-react'
import { useRef } from 'react'
import { ButtonLink } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Skeleton } from '../components/ui/EmptyState'
import { useGsap } from '../lib/motion'
import { useHealth } from '../lib/useHealth'

const CHECKS = [
  ['V1', 'Source span', 'The quote must match the message text exactly, at the stated position, and the message must exist.'],
  ['V2', 'Semantic support', 'The quote must actually contain the words that make it about this requirement.'],
  ['V3', 'Status', 'Hedges and vague wording are never confirmed. A conflict needs at least two real statements.'],
  ['V4', 'No invented details', 'Numbers and dates in a finding must appear in the client’s words, unless you wrote them as reviewer.'],
  ['V5', 'Real conflicts only', 'Conflicting values must genuinely disagree. Unresolved sides are never shown as confirmed.'],
  ['V6', 'Final brief gate', 'Only confirmed, verified and not-rejected findings enter the brief. Everything else is listed as held back.'],
] as const

export function HowItWorksPage() {
  const root = useRef<HTMLDivElement>(null)
  const health = useHealth()
  useGsap(root, ({ gsap }) => {
    gsap.from('[data-check]', { y: 24, opacity: 0, duration: 0.6, ease: 'power2.out', stagger: 0.07 })
  })
  return (
    <div ref={root}>
      <section className="mx-auto max-w-7xl px-4 pt-14 pb-16 sm:px-6 lg:pt-20">
        <p className="eyebrow mb-4 text-accent-ink">How it works</p>
        <h1 className="max-w-4xl text-5xl leading-[0.95] font-bold tracking-[-0.04em] sm:text-7xl">
          Nothing reaches the brief <span className="accent-serif">without proof.</span>
        </h1>
        <p className="mt-6 max-w-2xl text-lg text-muted">
          A rules engine reads every message and extracts requirements, vague terms, missing decisions and conflicts. Each one then has to pass six checks before it can be called confirmed.
        </p>
      </section>

      <section data-band className="bg-ink text-on-dark" aria-labelledby="checks-h">
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6">
          <h2 id="checks-h" className="mb-10 text-3xl font-bold sm:text-5xl">
            Six checks. <span className="accent-serif">Every time.</span>
          </h2>
          <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {CHECKS.map(([id, title, body]) => (
              <li key={id} data-check className="card flex flex-col gap-2 p-6 text-ink">
                <span className="font-display text-3xl font-bold text-accent">{id}</span>
                <h3 className="text-lg font-bold">{title}</h3>
                <p className="text-sm leading-relaxed text-muted">{body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-8 px-4 py-20 sm:px-6 lg:grid-cols-2">
        <div>
          <h2 className="text-3xl font-bold sm:text-4xl">
            Rules first. <span className="accent-serif">AI optional.</span>
          </h2>
          <p className="mt-4 text-muted">
            The core workflow runs on deterministic rules, with no API key and no paid service. If the server operator configures an AI model, you can choose to turn on an extra extraction step for each analysis. AI suggestions go through the same six checks, and every analysis is labelled with how it was produced.
          </p>
          <ul className="mt-6 flex flex-col gap-3 text-sm">
            <li className="flex gap-3"><Cpu size={18} aria-hidden="true" className="mt-0.5 shrink-0" /><span><span className="font-semibold">Rules-only analysis.</span> Nothing you paste leaves this server.</span></li>
            <li className="flex gap-3"><Sparkles size={18} aria-hidden="true" className="mt-0.5 shrink-0" /><span><span className="font-semibold">AI-assisted analysis.</span> Only when you tick the box, and only if the server has a model configured.</span></li>
            <li className="flex gap-3"><ShieldCheck size={18} aria-hidden="true" className="mt-0.5 shrink-0" /><span><span className="font-semibold">Rules fallback.</span> If the AI step fails, you get the rules result, clearly labelled as such.</span></li>
          </ul>
        </div>
        <Card className="flex flex-col gap-4 p-6">
          <h3 className="text-xl font-bold">This server</h3>
          {health.loading ? (
            <div className="flex flex-col gap-2"><Skeleton className="h-4 w-2/3" /><Skeleton className="h-4 w-1/2" /></div>
          ) : health.error ? (
            <p className="text-sm text-danger">The API is not reachable right now: {health.error.message}</p>
          ) : health.data ? (
            <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
              <dt className="text-muted">API status</dt><dd className="font-semibold">{health.data.status === 'ok' ? 'Online' : health.data.status}</dd>
              <dt className="text-muted">Version</dt><dd className="font-mono">{health.data.version}</dd>
              <dt className="text-muted">Database</dt><dd>{health.data.database === 'ok' ? 'Connected' : health.data.database}</dd>
              <dt className="text-muted">AI step</dt><dd>{health.data.llm_configured ? 'Available (optional)' : 'Not configured, rules-only'}</dd>
              <dt className="text-muted">Default mode</dt><dd>{health.data.default_analysis_mode === 'rules_only' ? 'Rules-only' : 'AI-assisted'}</dd>
            </dl>
          ) : null}
          <ButtonLink to="/analyze" className="mt-2 self-start" icon={<ArrowRight size={16} aria-hidden="true" />}>
            Try it on a real chat
          </ButtonLink>
        </Card>
      </section>
    </div>
  )
}
