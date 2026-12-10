import { LogOut, Menu, Moon, Sun, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../../auth/context'
import { cn } from '../../lib/format'
import { useTheme } from '../../lib/theme'
import { ButtonLink } from '../ui/Button'

export function Wordmark({ dark = false }: { dark?: boolean }) {
  return (
    <span className={cn('font-display text-xl font-bold tracking-tight', dark ? 'text-on-dark' : 'text-ink')}>
      Brief<span className="accent-serif text-[1.35rem]">Ready</span>
    </span>
  )
}

const linkCls = ({ isActive }: { isActive: boolean }) =>
  cn(
    'rounded-full px-4 py-2 text-sm font-semibold transition-colors',
    isActive ? 'bg-ink text-on-dark' : 'text-ink hover:bg-ivory',
  )

export function SiteNav() {
  const { user, isGuest, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()
  const { theme, toggle } = useTheme()
  useEffect(() => setOpen(false), [location.pathname])

  const links = [
    { to: '/analyze', label: 'Instant analysis' },
    { to: '/projects', label: 'Projects' },
    { to: '/how-it-works', label: 'How it works' },
  ]

  return (
    <header className="sticky top-0 z-40 px-3 pt-3 sm:px-6 sm:pt-4">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:rounded-full focus:bg-ink focus:px-4 focus:py-2 focus:text-on-dark">
        Skip to content
      </a>
      <nav aria-label="Main" className="mx-auto flex max-w-7xl items-center gap-3 rounded-full border-2 border-line bg-surface/95 py-2 pr-2 pl-5 backdrop-blur">
        <NavLink to="/" className="mr-auto shrink-0" aria-label="BriefReady home">
          <Wordmark />
        </NavLink>
        <ul className="hidden items-center gap-1 md:flex">
          {links.map((l) => (
            <li key={l.to}>
              <NavLink to={l.to} className={linkCls}>
                {l.label}
              </NavLink>
            </li>
          ))}
        </ul>
        <div className="hidden items-center gap-2 md:flex">
          {user ? (
            <>
              <span className="max-w-40 truncate text-sm text-muted" title={user.email}>
                {isGuest ? 'Guest workspace' : user.display_name}
              </span>
              <button
                type="button"
                onClick={() => { logout(); navigate('/') }}
                aria-label="Sign out"
                title="Sign out"
                className="grid size-10 place-items-center rounded-full border-[1.5px] border-line hover:bg-ivory"
              >
                <LogOut size={17} aria-hidden="true" />
              </button>
            </>
          ) : (
            <NavLink to="/login" className={linkCls}>
              Sign in
            </NavLink>
          )}
          <ButtonLink to="/analyze" size="sm">
            Analyse a chat
          </ButtonLink>
        </div>
        <button
          type="button"
          onClick={toggle}
          aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
          title={theme === 'dark' ? 'Light theme' : 'Dark theme'}
          className="grid size-10 shrink-0 place-items-center rounded-full border-[1.5px] border-line hover:bg-ivory"
        >
          {theme === 'dark' ? <Sun size={17} aria-hidden="true" /> : <Moon size={17} aria-hidden="true" />}
        </button>
        <button
          type="button"
          className="grid size-11 place-items-center rounded-full border-[1.5px] border-line md:hidden"
          aria-expanded={open}
          aria-controls="mobile-nav"
          aria-label={open ? 'Close menu' : 'Open menu'}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
        </button>
      </nav>
      {open ? (
        <div id="mobile-nav" className="mx-auto mt-2 max-w-7xl rounded-[var(--radius-panel)] border-2 border-line bg-surface p-3 shadow-offset md:hidden">
          <ul className="flex flex-col gap-1">
            {links.map((l) => (
              <li key={l.to}>
                <NavLink to={l.to} className={({ isActive }) => cn(linkCls({ isActive }), 'block py-3')}>
                  {l.label}
                </NavLink>
              </li>
            ))}
            <li className="mt-2 border-t-[1.5px] border-hairline pt-2">
              {user ? (
                <button type="button" onClick={() => { logout(); navigate('/') }} className="w-full rounded-full px-4 py-3 text-left text-sm font-semibold hover:bg-ivory">
                  Sign out ({isGuest ? 'guest' : user.display_name})
                </button>
              ) : (
                <NavLink to="/login" className={({ isActive }) => cn(linkCls({ isActive }), 'block py-3')}>
                  Sign in
                </NavLink>
              )}
            </li>
          </ul>
        </div>
      ) : null}
    </header>
  )
}
