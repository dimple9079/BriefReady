import { lazy, useEffect } from 'react'
import { createBrowserRouter, createHashRouter, RouterProvider, ScrollRestoration, Outlet } from 'react-router-dom'
import { AuthProvider } from './auth/AuthProvider'
import { RequireAuth } from './auth/RequireAuth'
import { Layout } from './components/layout/Layout'
import { config } from './config/env'
import { LandingPage } from './pages/LandingPage'

// Route-level code splitting (Phase 3, D-024): the landing page stays in the
// entry chunk; every other screen loads on first navigation.
const AuthPage = lazy(() => import('./pages/AuthPage').then((m) => ({ default: m.AuthPage })))
const HowItWorksPage = lazy(() => import('./pages/HowItWorksPage').then((m) => ({ default: m.HowItWorksPage })))
const InstantPage = lazy(() => import('./pages/InstantPage').then((m) => ({ default: m.InstantPage })))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage').then((m) => ({ default: m.NotFoundPage })))
const ProjectPage = lazy(() => import('./pages/ProjectPage').then((m) => ({ default: m.ProjectPage })))
const ProjectsPage = lazy(() => import('./pages/ProjectsPage').then((m) => ({ default: m.ProjectsPage })))
const SharedPage = lazy(() => import('./pages/SharedPage').then((m) => ({ default: m.SharedPage })))

function Root() {
  return (
    <>
      <ScrollRestoration />
      <Outlet />
    </>
  )
}

const routes = [
  {
    element: <Root />,
    children: [
      {
        element: <Layout />,
        children: [
          { index: true, element: <LandingPage /> },
          { path: 'analyze', element: <InstantPage /> },
          { path: 'how-it-works', element: <HowItWorksPage /> },
          { path: 'login', element: <AuthPage mode="login" key="login" /> },
          { path: 'register', element: <AuthPage mode="register" key="register" /> },
          { path: 'projects', element: <RequireAuth><ProjectsPage /></RequireAuth> },
          { path: 'projects/:projectId', element: <RequireAuth><ProjectPage /></RequireAuth> },
          { path: 'shared/:token', element: <SharedPage /> },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]

const router = config.routerMode === 'hash' ? createHashRouter(routes) : createBrowserRouter(routes, { basename: import.meta.env.BASE_URL.replace(/\/$/, '') || '/' })

/** Warm the most likely next screen (Instant analysis) once the browser is idle, so the first navigation is instant. */
function usePrefetchInstant() {
  useEffect(() => {
    const load = () => void import('./pages/InstantPage')
    if (typeof window.requestIdleCallback === 'function') {
      const id = window.requestIdleCallback(load, { timeout: 3000 })
      return () => window.cancelIdleCallback(id)
    }
    const t = setTimeout(load, 1500)
    return () => clearTimeout(t)
  }, [])
}

export default function App() {
  usePrefetchInstant()
  return (
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>
  )
}
