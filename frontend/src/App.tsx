import { lazy, Suspense, useEffect, useState } from 'react'
import AppShell from './components/AppShell'
import type { Page } from './components/AppShell'
import ViewState from './components/ViewState'

import Login from './pages/Login'
import { initialiseSession, logout } from './api/auth'
import type { Profile } from './types/auth'

const Admin = lazy(() => import('./pages/Admin'))
const Workspace = lazy(() => import('./pages/Workspace'))
const TeamInsights = lazy(() => import('./pages/TeamInsights'))

export default function App() {
  const [page, setPage] = useState<Page>('overview')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [clientId, setClientId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    initialiseSession()
      .then(({ clientId, profile }) => {
        if (active) {
          setClientId(clientId)
          setProfile(profile)
        }
      })
      .catch(() => {
        if (active)
          setError('Unable to connect to DataHub. Please reload to retry.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function handleLogout() {
    try {
      await logout()
      setProfile(null)
      setPage('overview')
    } catch {
      setError('Logout failed')
    }
  }

  if (loading) {
    return (
      <main className="loading-screen">
        <ViewState kind="loading" title="Opening your workspace">
          Connecting to DataHub...
        </ViewState>
      </main>
    )
  }

  if (!profile) {
    return (
      <>
        {error && (
          <p role="alert" className="error page-alert">
            {error}
          </p>
        )}
        <Login clientId={clientId} onLogin={setProfile} />
      </>
    )
  }

  const isWorkspace =
    page === 'overview' ||
    page === 'github' ||
    page === 'jira' ||
    page === 'calendar' ||
    page === 'slack' ||
    page === 'teams'

  return (
    <AppShell
      profile={profile}
      page={page}
      onNavigate={setPage}
      onLogout={() => void handleLogout()}
    >
      {error && <p className="error">{error}</p>}

      <Suspense fallback={<ViewState kind="loading" title="Opening view" />}>
        {page === 'insights' ? (
          <TeamInsights />
        ) : isWorkspace ? (
          <Workspace
            key={page}
            profile={profile}
            provider={page === 'overview' ? '' : page}
            onProviderChange={(value) => setPage(value || 'overview')}
          />
        ) : (
          profile.platform_role === 'admin' && <Admin section={page} />
        )}
      </Suspense>
    </AppShell>
  )
}
