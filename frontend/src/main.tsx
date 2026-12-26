import { createRoot } from 'react-dom/client'
import { createBrowserRouter, Link, Navigate, Outlet, RouterProvider, useLocation } from 'react-router-dom'
import { AuthProvider, useAuth } from './auth'
import { message } from './api'
import { AuthPage } from './pages/AuthPage'
import { Dashboard } from './pages/Dashboard'
import { Notice } from './ui'
import './style.css'

function Protected() {
  const auth = useAuth()
  const location = useLocation()
  if (auth.pending) return <main className="center" role="status">Loading workspace…</main>
  if (auth.error) return <main className="center"><Notice text={message(auth.error)} /><button onClick={auth.retry}>Retry</button></main>
  return auth.user ? <Outlet /> : <Navigate to="/login" state={{ from: location.pathname }} replace />
}

const router = createBrowserRouter([
  { path: '/login', element: <AuthPage /> },
  { path: '/register', element: <AuthPage register /> },
  {
    element: <Protected />,
    children: [
      { path: '/', element: <Dashboard /> },
      { path: '/documents/:id', lazy: async () => ({ Component: (await import('./pages/EditorPage')).EditorPage }),
        HydrateFallback: () => <main className="center" role="status">Opening document…</main> },
    ],
  },
  { path: '*', element: <main className="center"><h1>Page unavailable</h1><Link to="/">Back to documents</Link></main> },
])

createRoot(document.getElementById('root')!).render(
  <AuthProvider><RouterProvider router={router} /></AuthProvider>,
)
