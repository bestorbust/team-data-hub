import { useEffect, useState } from 'react'
import { isAxiosError } from 'axios'
import AppShell from './components/AppShell'
import type { Page } from './components/AppShell'
import ViewState from './components/ViewState'

import Login from './pages/Login'
import Admin from './pages/Admin'
import Workspace from './pages/Workspace'
import TeamInsights from './pages/TeamInsights'
import { getGoogleConfig, getProfile, logout } from './api/auth'
import type { Profile } from './types/auth'

export default function App() {
  const [page, setPage] = useState<Page>('overview')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [clientId, setClientId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    async function initialise() {
      try {
        setClientId(await getGoogleConfig())

        try {
          setProfile(await getProfile())
        } catch (err) {
          if (!isAxiosError(err) || err.response?.status !== 401) {
            throw err
          }
        }
      } catch {
        setError('Unable to initialise DataHub')
      } finally {
        setLoading(false)
      }
    }

    void initialise()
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
    </AppShell>
  )
}
