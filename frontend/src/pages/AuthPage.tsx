import { ArrowRight, UserRound } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { toApiError, describeError, type ApiError } from '../api/errors'
import { useAuth } from '../auth/context'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { TextField } from '../components/ui/Field'
import { Notice } from '../components/ui/Notice'

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { login, register, startGuest } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/projects'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [pending, setPending] = useState<'form' | 'guest' | null>(null)
  const [error, setError] = useState<ApiError | null>(null)

  const run = async (kind: 'form' | 'guest', fn: () => Promise<unknown>, to: string) => {
    setPending(kind)
    setError(null)
    try {
      await fn()
      navigate(to, { replace: true })
    } catch (e) {
      setError(await toApiError(e))
    } finally {
      setPending(null)
    }
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    void run('form', () => (mode === 'login' ? login(email.trim(), password) : register(email.trim(), password, name.trim())), from)
  }

  return (
    <div className="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 lg:grid-cols-2 lg:items-center lg:py-20">
      <div>
        <p className="eyebrow mb-3 flex items-center gap-2"><span className="size-2 rounded-full bg-accent" aria-hidden="true" /> Projects workspace</p>
        <h1 className="text-4xl leading-[1.02] font-bold sm:text-6xl">
          {mode === 'login' ? 'Welcome back.' : 'Save every brief.'} <span className="accent-serif">{mode === 'login' ? 'Pick up the thread.' : 'Share the proof.'}</span>
        </h1>
        <p className="mt-4 max-w-md text-lg text-muted">
          An account keeps your projects, review decisions, versions and share links. You don’t need one to try BriefReady.
        </p>
      </div>
      <div className="flex flex-col gap-5">
        <Card className="p-6 sm:p-8">
          <h2 className="mb-5 text-2xl font-bold">{mode === 'login' ? 'Sign in' : 'Create an account'}</h2>
          <form onSubmit={submit} className="flex flex-col gap-4">
            {error && pending === null ? <Notice tone="error">{describeError(error)}</Notice> : null}
            {mode === 'register' ? <TextField label="Your name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} autoComplete="name" /> : null}
            <TextField label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
            <TextField
              label="Password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={mode === 'register' ? 8 : 1}
              maxLength={128}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              hint={mode === 'register' ? 'At least 8 characters.' : undefined}
            />
            <Button type="submit" size="lg" loading={pending === 'form'} icon={<ArrowRight size={18} aria-hidden="true" />}>
              {mode === 'login' ? 'Sign in' : 'Create account'}
            </Button>
          </form>
          <p className="mt-5 text-sm text-muted">
            {mode === 'login' ? (
              <>New here? <Link to="/register" state={location.state} className="font-semibold text-ink underline">Create an account</Link></>
            ) : (
              <>Already have an account? <Link to="/login" state={location.state} className="font-semibold text-ink underline">Sign in</Link></>
            )}
          </p>
        </Card>
        <div className="flex flex-col items-start gap-3 rounded-[var(--radius-card)] border-2 border-dashed border-line p-5 sm:flex-row sm:items-center">
          <UserRound size={22} aria-hidden="true" className="shrink-0 text-accent-ink" />
          <p className="flex-1 text-sm">
            <span className="font-semibold">No account? Use a guest workspace.</span> Passwordless, comes with a sample project, and lasts 3 hours.
          </p>
          <Button
            variant="dark"
            size="sm"
            loading={pending === 'guest'}
            onClick={() =>
              void run('guest', async () => {
                const s = await startGuest()
                return s
              }, '/projects')
            }
          >
            Continue as guest
          </Button>
        </div>
      </div>
    </div>
  )
}
