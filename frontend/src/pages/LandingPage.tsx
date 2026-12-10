import { ArrowRight } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { toApiError, describeError } from '../api/errors'
import { useAuth } from '../auth/context'
import { StatusBadge } from '../components/analysis/StatusBadge'
import { ButtonLink } from '../components/ui/Button'
import { CheckSticker, QuoteTile, Spark } from '../components/ui/Decor'
import { Notice } from '../components/ui/Notice'
import { Ticket } from '../components/ui/Ticket'
import { statusHint } from '../lib/labels'
import { useGsap } from '../lib/motion'

const STATES = [
  { status: 'confirmed', title: 'Said it, in writing.', body: 'The client stated it explicitly. BriefReady keeps the exact quote and the message it came from.' },
  { status: 'unclear', title: '“Modern”, “simple”, “like Zomato”.', body: 'Vague words are flagged, never confirmed. Each comes with a question that pins it down.' },
  { status: 'missing', title: 'Nobody mentioned it.', body: 'The decisions this type of project needs but nobody made: hosting, content, payments, deadlines.' },
  { status: 'conflict', title: '₹40k on Monday. ₹25k on Friday.', body: 'Incompatible statements are put side by side so you can settle them before you quote.' },
] as const

const STEPS = [
  { n: '01', title: 'Paste the conversation', body: 'WhatsApp exports, email threads or messages one at a time, in English or Hinglish. Every message gets a stable ID.' },
  { n: '02', title: 'Read the evidence', body: 'Every finding links to the words it came from. Click a quote to jump to it in the thread.' },
  { n: '03', title: 'Review it yourself', body: 'Accept, edit, reject or add findings. Resolve conflicts. Coverage rises as open items get settled.' },
  { n: '04', title: 'Send a brief you can defend', body: 'Only confirmed items reach the brief. Unclear and missing items become client questions in a formal or WhatsApp tone.' },
]

export function LandingPage() {
  const root = useRef<HTMLDivElement>(null)
  const { session, startGuest } = useAuth()
  const navigate = useNavigate()
  const [guestPending, setGuestPending] = useState(false)
  const [guestError, setGuestError] = useState<string | null>(null)

  useGsap(root, ({ gsap }) => {
    gsap.from('[data-hero-line]', { yPercent: 40, opacity: 0, duration: 0.8, ease: 'power3.out', stagger: 0.12 })
    gsap.from('[data-hero-fade]', { y: 16, opacity: 0, duration: 0.7, ease: 'power2.out', delay: 0.35, stagger: 0.08 })
    gsap.from('[data-ticket]', { y: 60, opacity: 0, rotate: 0, duration: 0.9, ease: 'back.out(1.4)', delay: 0.25, stagger: 0.12 })
    gsap.to('[data-float]', { y: -10, duration: 2.6, ease: 'sine.inOut', yoyo: true, repeat: -1, stagger: 0.5 })
    gsap.utils.toArray<HTMLElement>('[data-reveal]').forEach((el) => {
      gsap.from(el, { y: 28, opacity: 0, duration: 0.7, ease: 'power2.out', scrollTrigger: { trigger: el, start: 'top 85%', once: true } })
    })
  })

  const openGuest = async () => {
    if (session) {
      navigate('/projects')
      return
    }
    setGuestPending(true)
    setGuestError(null)
    try {
      const s = await startGuest()
      navigate(s.demo_project_id ? `/projects/${s.demo_project_id}` : '/projects')
    } catch (e) {
      setGuestError(describeError(await toApiError(e)))
    } finally {
      setGuestPending(false)
    }
  }

  return (
    <div ref={root}>
      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="mx-auto grid max-w-7xl gap-12 px-4 pt-14 pb-20 sm:px-6 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-center lg:pt-20 lg:pb-28">
          <div className="relative">
            <p data-hero-fade className="eyebrow mb-6 flex items-center gap-2 text-ink">
              <span className="size-2.5 rounded-full bg-accent" aria-hidden="true" /> Client chats → verified briefs
            </p>
            <h1 className="text-[clamp(3rem,8vw,6.75rem)] leading-[0.92] font-bold tracking-[-0.045em]">
              <span data-hero-line className="block">Don’t guess</span>
              <span data-hero-line className="block">the brief.</span>
              <span data-hero-line className="accent-serif block text-[1.08em] leading-[0.95]">Prove it.</span>
            </h1>
            <p data-hero-fade className="mt-8 max-w-xl text-lg leading-relaxed text-muted sm:text-xl">
              BriefReady reads your client’s messages and shows what they actually confirmed, what’s vague, what’s missing and where they contradicted themselves. Every point links back to their own words.
            </p>
            <div data-hero-fade className="mt-9 flex flex-wrap items-center gap-3">
              <ButtonLink to="/analyze" size="lg" icon={<ArrowRight size={18} aria-hidden="true" />}>
                Analyse a conversation
              </ButtonLink>
              <ButtonLink to="/how-it-works" size="lg" variant="secondary">
                How it works
              </ButtonLink>
            </div>
            <p data-hero-fade className="mt-4 text-sm text-muted">No sign-up and no AI key needed. Rules-only analysis never sends your text to an AI provider.</p>
            <Spark className="absolute -top-6 right-4 hidden size-12 lg:block" />
          </div>

          <div className="relative flex flex-col gap-5 lg:pr-6 lg:pl-8">
            <QuoteTile className="absolute -top-10 -left-4 z-10 hidden rotate-[-10deg] lg:grid" />
            <div data-float className="absolute -right-3 -bottom-8 z-10 hidden lg:block">
              <CheckSticker className="rotate-[8deg]" />
            </div>
            <div data-ticket className="rotate-[-2deg]">
              <Ticket eyebrow="No account needed" title="Instant analysis" body="Paste a chat, see every finding with its source quote." cta="Paste a chat" to="/analyze" />
            </div>
            <div data-ticket className="rotate-[1.5deg] lg:-translate-x-4">
              <Ticket
                eyebrow="Passwordless"
                title="Guest workspace"
                body="Review, edit and resolve findings in a sample project."
                cta={session ? 'Open projects' : 'Try it now'}
                onClick={() => void openGuest()}
                pending={guestPending}
              />
            </div>
            <div data-ticket className="rotate-[-1deg]">
              <Ticket eyebrow="Keep your work" title="Projects & sharing" body="Versions, read-only links for clients, signed webhooks." cta={session ? 'Your projects' : 'Sign in'} to={session ? '/projects' : '/login'} />
            </div>
            {guestError ? <Notice tone="error">{guestError}</Notice> : null}
          </div>
        </div>
      </section>

      {/* Four states — dark section */}
      <section data-band className="bg-ink text-on-dark" aria-labelledby="states-h">
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:py-28">
          <div data-reveal className="mb-12 grid gap-6 lg:grid-cols-2 lg:items-end">
            <h2 id="states-h" className="text-4xl leading-[1] font-bold sm:text-6xl">
              Four states.
              <br />
              <span className="accent-serif">Zero guesswork.</span>
            </h2>
            <p className="max-w-lg text-lg text-on-dark-muted lg:justify-self-end">
              Every finding gets exactly one status, shown with an icon and a label as well as a colour. Only confirmed findings can reach the brief.
            </p>
          </div>
          <ul className="grid gap-5 md:grid-cols-2 lg:grid-cols-[1.15fr_1fr_1fr_1.15fr]">
            {STATES.map((s, i) => (
              <li key={s.status} data-reveal className={`card flex flex-col gap-4 p-6 text-ink ${i % 2 === 1 ? 'lg:mt-10' : ''}`}>
                <StatusBadge status={s.status} />
                <h3 className="text-xl leading-snug font-bold">{s.title}</h3>
                <p className="text-sm leading-relaxed text-muted">{s.body}</p>
                <p className="mt-auto border-t-[1.5px] border-dashed border-line pt-3 text-xs text-muted">{statusHint[s.status]}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Workflow */}
      <section aria-labelledby="flow-h" className="relative">
        <div className="mx-auto grid max-w-7xl gap-12 px-4 py-20 sm:px-6 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)] lg:py-28">
          <div data-reveal className="lg:sticky lg:top-28 lg:self-start">
            <p className="eyebrow mb-3 text-accent-ink">The workflow</p>
            <h2 id="flow-h" className="text-4xl leading-[1.02] font-bold sm:text-5xl">
              From “sounds good” to <span className="accent-serif">signed off.</span>
            </h2>
            <p className="mt-4 text-muted">Four steps, with nothing hidden. You can check every number on screen against the conversation.</p>
          </div>
          <ol className="flex flex-col">
            {STEPS.map((s) => (
              <li key={s.n} data-reveal className="grid grid-cols-[4.5rem_1fr] gap-4 border-t-2 border-line py-8 sm:grid-cols-[7rem_1fr]">
                <span className="font-display text-4xl font-bold text-accent sm:text-5xl">{s.n}</span>
                <div>
                  <h3 className="text-2xl font-bold">{s.title}</h3>
                  <p className="mt-2 max-w-xl leading-relaxed text-muted">{s.body}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* CTA band */}
      <section className="px-4 pb-20 sm:px-6">
        <div data-reveal data-band="cta" className="relative mx-auto flex max-w-7xl flex-col items-start gap-6 overflow-hidden rounded-[var(--radius-panel)] border-2 border-line bg-accent px-6 py-12 shadow-offset-lg sm:px-12 lg:flex-row lg:items-center lg:justify-between">
          <h2 className="max-w-2xl text-3xl leading-tight font-bold text-ink sm:text-5xl">
            Your next client chat is <span className="font-serif font-normal italic">already in your phone.</span>
          </h2>
          <ButtonLink to="/analyze" size="lg" variant="dark" icon={<ArrowRight size={18} aria-hidden="true" />}>
            Analyse it now
          </ButtonLink>
          <Spark className="absolute -right-4 -bottom-6 size-24 opacity-90" />
        </div>
      </section>
    </div>
  )
}
