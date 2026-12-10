import { createBrowserRouter, createHashRouter, RouterProvider, ScrollRestoration, Outlet } from 'react-router-dom'
import { AuthProvider } from './auth/AuthProvider'
import { RequireAuth } from './auth/RequireAuth'
import { Layout } from './components/layout/Layout'
import { config } from './config/env'
import { AuthPage } from './pages/AuthPage'
import { HowItWorksPage } from './pages/HowItWorksPage'
import { InstantPage } from './pages/InstantPage'
import { LandingPage } from './pages/LandingPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { ProjectPage } from './pages/ProjectPage'
import { ProjectsPage } from './pages/ProjectsPage'
import { SharedPage } from './pages/SharedPage'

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

export default function App() {
  return (
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>
  )
}
